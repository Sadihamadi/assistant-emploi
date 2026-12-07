"""Assistant de recherche d'emploi et de candidature — interface Streamlit.

Lancement (depuis la racine du projet) :
    streamlit run app.py

Ce fichier ne fait que de l'affichage : la logique est dans le paquet ``assistant`` et elle est testée
hors ligne (recherche et filtres : ``assistant.recherche`` ; base et favoris : ``assistant.stockage``).
"""

from __future__ import annotations

import csv
import io
from contextlib import redirect_stdout
from pathlib import Path

import streamlit as st

import collecter
from assistant import stockage
from assistant.recherche import (EMPLOIS, NOMS_SOURCES, STAGES, TOUS, TRI_DATE, TRI_PERTINENCE, Filtres,
                                 anciennete_texte, choix_possibles, est_un_stage, filtrer, statistiques)
from assistant.traitement.nettoyage import JOURS_MAX, age_jours

PAR_PAGE = 20
NOMS_STATUTS = {"ok": "✅ ok", "vide": "⚠️ vide", "erreur": "❌ erreur"}

st.set_page_config(page_title="Assistant emploi", page_icon="💼", layout="wide")


# --- Données ---------------------------------------------------------------------------------------

def connexion():
    """Une connexion par affichage : Streamlit relance le script à chaque clic."""
    return stockage.connecter(stockage.BASE_PAR_DEFAUT)


def lancer_collecter(arguments: list[str]) -> tuple[int, str]:
    """Lance collecter.py dans l'application et renvoie (code de sortie, texte affiché)."""
    sortie = io.StringIO()
    with redirect_stdout(sortie):
        code = collecter.main(arguments)
    return code, sortie.getvalue()


def preparer_base() -> None:
    """Au premier lancement (après un git clone), la base est construite à partir de donnees/brut/."""
    base = stockage.BASE_PAR_DEFAUT
    deja_remplie = False
    if base.exists():
        c = connexion()
        try:
            deja_remplie = c.execute("SELECT COUNT(*) FROM offres").fetchone()[0] > 0
        finally:
            c.close()
    if not deja_remplie and any(collecter.DOSSIER_BRUT.glob("offres_*.json")):
        with st.spinner("Première ouverture : construction de la base à partir des offres déjà collectées…"):
            lancer_collecter(["--depuis-brut"])


def charger() -> tuple[list[dict], dict[str, str | None], dict | None, list[dict]]:
    c = connexion()
    try:
        return stockage.lister(c), stockage.favoris(c), stockage.derniere_collecte(c), stockage.historique(c)
    finally:
        c.close()


def basculer_favori(offre_id: str, est_favori: bool) -> None:
    c = connexion()
    try:
        if est_favori:
            stockage.retirer_favori(c, offre_id)
        else:
            stockage.ajouter_favori(c, offre_id)
    finally:
        c.close()


def enregistrer_note(offre_id: str, cle: str) -> None:
    c = connexion()
    try:
        stockage.ajouter_favori(c, offre_id, st.session_state.get(cle, ""))
    finally:
        c.close()


# --- Barre latérale : filtres et actualisation ------------------------------------------------------

def barre_laterale(offres: list[dict]) -> Filtres:
    choix = choix_possibles(offres)
    st.sidebar.header("🔎 Filtres")
    mots = st.sidebar.text_input("Mots-clés", placeholder="ex. python, support, développeur")
    type_offre = st.sidebar.radio("Type", [TOUS, STAGES, EMPLOIS], horizontal=True)
    lieu = st.sidebar.text_input("Lieu contient", placeholder="ex. Québec, Lévis, Télétravail")
    sources = st.sidebar.multiselect("Sources", choix["sources"], format_func=lambda s: NOMS_SOURCES.get(s, s))
    modalites = st.sidebar.multiselect("Modalité", choix["modalites"])
    competences = st.sidebar.multiselect("Compétences (toutes requises)", choix["competences"])
    periode = st.sidebar.selectbox("Publiées depuis", ["Toutes", "7 jours", "30 jours", "60 jours"])
    tri = st.sidebar.radio("Trier par", [TRI_DATE, TRI_PERTINENCE])
    with st.sidebar.expander("Options d'affichage"):
        masquer_anciennes = st.checkbox(f"Masquer les offres de plus de {JOURS_MAX} jours")
        inclure_hors_ti = st.checkbox("Montrer aussi les offres hors informatique")
    return Filtres(mots=mots, sources=sources, lieu=lieu, type_offre=type_offre, modalites=modalites,
                   competences=competences, publiees_depuis=None if periode == "Toutes" else int(periode.split()[0]),
                   inclure_hors_ti=inclure_hors_ti, masquer_anciennes=masquer_anciennes, tri=tri)


def zone_actualisation() -> None:
    st.sidebar.divider()
    st.sidebar.header("🔄 Actualiser les offres")
    mode = st.sidebar.radio("Mode", ["Collecte en ligne", "Sans Internet (fichiers déjà collectés)"],
                            help="Sans Internet : reconstruit la base à partir de donnees/brut/.")
    arguments = ["--depuis-brut"]
    if mode == "Collecte en ligne":
        fiches = st.sidebar.slider("Fiches détaillées par source", 0, 20, 5,
                                   help="Plus de fiches = plus de descriptions, mais plus long (5 s par fiche "
                                        "sur le Guichet-Emplois).")
        pages = st.sidebar.slider("Pages de résultats par source", 1, 3, 1)
        arguments = ["--pages", str(pages), "--fiches", str(fiches)]
        st.sidebar.caption("Durée : environ 2 minutes avec les valeurs par défaut.")
    if st.sidebar.button("Lancer", type="primary", use_container_width=True):
        with st.spinner("Collecte et traitement en cours…"):
            code, journal = lancer_collecter(arguments)
        st.session_state["journal_collecte"] = (code, journal)
        st.rerun()


# --- Affichage d'une offre -------------------------------------------------------------------------

def ligne_infos(offre: dict) -> str:
    morceaux = [offre.get("entreprise") or "Entreprise non précisée", offre.get("lieu") or "Lieu non précisé",
                NOMS_SOURCES.get(offre["source"], offre["source"]), anciennete_texte(offre.get("date_publication"))]
    if offre.get("modalite"):
        morceaux.append(offre["modalite"])
    return " · ".join(morceaux)


def etiquettes(offre: dict) -> str:
    marques = []
    if offre.get("statut_stage") == "confirmed_stage":
        marques.append("🎓 Stage")
    elif offre.get("statut_stage") == "possible_stage":
        marques.append("🎓 Stage possible")
    age = age_jours(offre.get("date_publication"))
    if age is not None and age <= 7:
        marques.append("🆕 Récente")
    if age is not None and age > JOURS_MAX:
        marques.append(f"⚠️ Plus de {JOURS_MAX} jours")
    if offre.get("pertinente_ti") is False:
        marques.append("Hors informatique")
    if offre.get("doublons"):
        marques.append(f"🔗 Vue sur {len(offre['doublons']) + 1} diffuseurs")
    return "  ".join(marques)


def afficher_offre(offre: dict, est_favori: bool, prefixe: str) -> None:
    with st.container(border=True):
        gauche, droite = st.columns([5, 1])
        with gauche:
            st.markdown(f"**{offre['titre']}**")
            st.caption(ligne_infos(offre))
            marques = etiquettes(offre)
            if marques:
                st.markdown(marques)
            if offre.get("competences"):
                st.markdown(" ".join(f"`{c}`" for c in offre["competences"]))
        with droite:
            libelle = "★ Retirer" if est_favori else "☆ Favori"
            if st.button(libelle, key=f"{prefixe}-fav-{offre['id']}", use_container_width=True):
                basculer_favori(offre["id"], est_favori)
                st.rerun()
            st.link_button("Voir l'offre ↗", offre["url"], use_container_width=True)
        with st.expander("Détails"):
            details = {
                "Salaire": offre.get("salaire"),
                "Type de poste": offre.get("type_poste"),
                "Publiée le": offre.get("date_publication"),
                "Relayée depuis": offre.get("source_partenaire"),
                "Aussi publiée sous": ", ".join(offre.get("doublons") or []) or None,
                "Identifiant": offre["id"],
            }
            for nom, valeur in details.items():
                st.markdown(f"**{nom} :** {valeur if valeur else '—'}")
            if offre.get("description"):
                st.markdown("**Description**")
                st.text(offre["description"])
            else:
                st.info("Description non collectée : la fiche de cette offre n'a pas été ouverte, "
                        "ou le site ne la donne pas. Ouvrez l'offre originale.")


def afficher_liste(offres: list[dict], favoris: dict, prefixe: str) -> None:
    if not offres:
        st.info("Aucune offre ne correspond à ces filtres.")
        return
    pages = (len(offres) - 1) // PAR_PAGE + 1
    page = 1
    if pages > 1:
        page = st.number_input(f"Page (sur {pages})", 1, pages, 1, key=f"{prefixe}-page")
    for offre in offres[(page - 1) * PAR_PAGE: page * PAR_PAGE]:
        afficher_offre(offre, offre["id"] in favoris, prefixe)


# --- Onglets ---------------------------------------------------------------------------------------

def onglet_offres(offres: list[dict], favoris: dict, filtres: Filtres) -> None:
    stats = statistiques(offres)
    colonnes = st.columns(4)
    colonnes[0].metric("Offres actives", stats["total"])
    colonnes[1].metric("Domaine TI", stats["ti"])
    colonnes[2].metric("Stages", stats["stages"])
    colonnes[3].metric("Publiées cette semaine", stats["recentes"])
    resultat = filtrer(offres, filtres, set(favoris))
    st.subheader(f"{len(resultat)} offre{'s' if len(resultat) > 1 else ''}")
    afficher_liste(resultat, favoris, "offres")


def favoris_en_csv(offres: list[dict], favoris: dict) -> bytes:
    sortie = io.StringIO()
    ecrivain = csv.writer(sortie, delimiter=";")
    ecrivain.writerow(["Titre", "Entreprise", "Lieu", "Source", "Publiée le", "Lien", "Ma note"])
    for o in offres:
        ecrivain.writerow([o["titre"], o.get("entreprise") or "", o.get("lieu") or "",
                           NOMS_SOURCES.get(o["source"], o["source"]), o.get("date_publication") or "",
                           o["url"], favoris.get(o["id"]) or ""])
    return sortie.getvalue().encode("utf-8-sig")             # utf-8-sig : accents corrects dans Excel


def onglet_favoris(offres: list[dict], favoris: dict) -> None:
    choisies = [o for o in offres if o["id"] in favoris]
    if not choisies:
        st.info("Aucun favori pour l'instant. Cliquez sur « ☆ Favori » à côté d'une offre pour la garder ici.")
        return
    st.download_button("Télécharger mes favoris (CSV pour Excel)", favoris_en_csv(choisies, favoris),
                       file_name="mes_favoris.csv", mime="text/csv")
    for offre in choisies:
        afficher_offre(offre, True, "favoris")
        cle = f"note-{offre['id']}"
        st.text_input("Ma note", value=favoris.get(offre["id"]) or "", key=cle,
                      placeholder="ex. postuler avant vendredi", on_change=enregistrer_note, args=(offre["id"], cle))
    inactifs = set(favoris) - {o["id"] for o in offres}
    if inactifs:
        st.warning(f"{len(inactifs)} favori(s) ne sont plus en ligne : l'offre a disparu lors d'une collecte.")


def onglet_collecte(derniere: dict | None, historique: list[dict]) -> None:
    if "journal_collecte" in st.session_state:
        code, journal = st.session_state.pop("journal_collecte")
        (st.success if code == 0 else st.error)("Collecte terminée." if code == 0 else "Aucune offre collectée.")
        with st.expander("Journal de la collecte", expanded=code != 0):
            st.code(journal or "(rien)", language=None)
    if not derniere:
        st.info("Aucune collecte enregistrée. Utilisez « Actualiser les offres » dans la barre latérale.")
        return
    st.markdown(f"**Dernière collecte :** {derniere['date'][:16].replace('T', ' à ')} (UTC)")
    rapport = derniere.get("rapport") or {}
    if rapport.get("sources"):
        st.dataframe(
            [{"Source": s["nom"], "État": NOMS_STATUTS.get(s["statut"], s["statut"]), "Offres": s["offres"],
              "Descriptions": s["descriptions"], "Erreur": s["erreur"] or ""} for s in rapport["sources"]],
            hide_index=True, use_container_width=True)
    st.markdown("**Historique**")
    st.dataframe(
        [{"Date": h["date"][:16].replace("T", " "), "Reçues": h["recues"], "Nouvelles": h["nouvelles"],
          "Déjà connues": h["mises_a_jour"], "Revenues": h["reactivees"], "Disparues": h["disparues"],
          "Sources qui ont répondu": ", ".join(NOMS_SOURCES.get(s, s) for s in h["sources_ok"])}
         for h in historique],
        hide_index=True, use_container_width=True)


# --- Page --------------------------------------------------------------------------------------------

def main() -> None:
    preparer_base()
    offres, favoris, derniere, historique = charger()

    st.title("💼 Assistant de recherche d'emploi")
    st.caption("Offres en informatique au Québec et au Canada, sur 5 sources : "
               + ", ".join(NOMS_SOURCES.values()) + ".")

    filtres = barre_laterale(offres)
    zone_actualisation()

    onglets = st.tabs(["🔎 Offres", f"⭐ Favoris ({len(favoris)})", "📊 Collecte"])
    with onglets[0]:
        onglet_offres(offres, favoris, filtres)
    with onglets[1]:
        onglet_favoris(offres, favoris)
    with onglets[2]:
        onglet_collecte(derniere, historique)


main()

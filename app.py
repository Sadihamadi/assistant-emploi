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
from assistant.classement import classer, competences_a_developper
from assistant.cv import Profil, analyser_cv, lire_cv
from assistant.recherche import (EMPLOIS, NOMS_SOURCES, STAGES, TOUS, TRI_DATE, TRI_PERTINENCE, Filtres,
                                 anciennete_texte, choix_possibles, est_un_stage, filtrer, statistiques)
from assistant.traitement.competences import MOTIFS_COMPETENCES
from assistant.traitement.nettoyage import JOURS_MAX, age_jours

PAR_PAGE = 20
CV_EXEMPLE = Path(__file__).resolve().parent / "docs" / "exemples" / "cv_exemple.txt"
COMPETENCES_CONNUES = [nom for nom, _ in MOTIFS_COMPETENCES]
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


def charger() -> tuple[list[dict], dict[str, str | None], dict | None, list[dict], dict | None]:
    c = connexion()
    try:
        return (stockage.lister(c), stockage.favoris(c), stockage.derniere_collecte(c), stockage.historique(c),
                stockage.lire_profil(c))
    finally:
        c.close()


def sauvegarder_profil(profil: Profil, texte_cv: str | None, nom_fichier: str | None) -> None:
    c = connexion()
    try:
        stockage.enregistrer_profil(c, profil.en_dict(), texte_cv, nom_fichier)
    finally:
        c.close()


def effacer_profil() -> None:
    c = connexion()
    try:
        stockage.effacer_profil(c)
    finally:
        c.close()


def liste_de_texte(texte: str) -> list[str]:
    """« développeur, support ; analyste » → ["développeur", "support", "analyste"]."""
    return [m.strip() for m in texte.replace(";", ",").split(",") if m.strip()]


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
    sources = st.sidebar.multiselect("Sources", choix["sources"], format_func=lambda s: NOMS_SOURCES.get(s, s),
                                     placeholder="Toutes les sources")
    modalites = st.sidebar.multiselect("Modalité", choix["modalites"], placeholder="Toutes les modalités")
    competences = st.sidebar.multiselect("Compétences (toutes requises)", choix["competences"],
                                         placeholder="Choisir des compétences")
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

def titre_affiche(offre: dict) -> str:
    """Première lettre en majuscule (le Guichet-Emplois écrit « architecte de systèmes… »)."""
    titre = offre["titre"]
    return titre[:1].upper() + titre[1:]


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
            st.markdown(f"**{titre_affiche(offre)}**")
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


def onglet_cv(enregistre: dict | None) -> None:
    st.markdown("Votre CV reste sur cet ordinateur : il n'est **jamais** publié sur GitHub ni envoyé ailleurs. "
                "Rangez le fichier dans `mes_documents/` (dossier exclu du dépôt).")
    fichier = st.file_uploader("Importer mon CV (PDF, Word ou texte)", type=["pdf", "docx", "txt", "md"])
    if fichier is not None and st.session_state.get("cv_fichier") != (fichier.name, fichier.size):
        try:
            texte = lire_cv(fichier.name, fichier.getvalue())
            st.session_state["cv_importe"] = (fichier.name, texte, analyser_cv(texte))
            st.session_state["cv_fichier"] = (fichier.name, fichier.size)
        except ValueError as erreur:
            st.error(f"Lecture impossible : {erreur}")
    if st.button("Essayer avec le CV d'exemple (candidate fictive)"):
        texte = CV_EXEMPLE.read_text(encoding="utf-8")
        st.session_state["cv_importe"] = (CV_EXEMPLE.name, texte, analyser_cv(texte))

    importe = st.session_state.get("cv_importe")
    if importe:
        nom, texte_cv, profil = importe
        ancien = Profil.depuis_dict(enregistre["profil"]) if enregistre else Profil()
        # Les préférences déjà choisies sont gardées ; seul ce qui vient du CV est remplacé.
        profil.postes_vises, profil.lieux = ancien.postes_vises, ancien.lieux
        profil.accepte_teletravail, profil.type_recherche = ancien.accepte_teletravail, ancien.type_recherche
        st.success(f"CV « {nom} » lu : {len(profil.competences)} compétences reconnues. "
                   "Vérifiez le profil ci-dessous, puis enregistrez-le.")
    elif enregistre:
        nom, texte_cv, profil = enregistre.get("nom_fichier"), None, Profil.depuis_dict(enregistre["profil"])
        st.caption(f"Profil enregistré le {enregistre['modifie_le'][:10]}"
                   + (f" à partir de « {nom} »" if nom else "") + ".")
    else:
        st.info("Importez votre CV pour obtenir un classement des offres selon votre profil.")
        return

    with st.form("profil"):
        st.subheader("Ce que contient votre CV")
        options = sorted(set(COMPETENCES_CONNUES) | set(profil.competences), key=str.casefold)
        reconnues = [c for c in profil.competences if c in COMPETENCES_CONNUES]
        autres_existantes = [c for c in profil.competences if c not in COMPETENCES_CONNUES]
        competences = st.multiselect("Compétences (retirez une erreur, ajoutez un oubli)", options, default=reconnues,
                                     placeholder="Choisir des compétences")
        autres = st.text_input("Autres compétences, séparées par des virgules", ", ".join(autres_existantes),
                               help="Une compétence hors de la liste compte si elle est écrite dans l'offre.")
        langues = st.multiselect("Langues", ["Français", "Anglais", "Espagnol"], default=profil.langues,
                                 placeholder="Choisir des langues")
        st.caption("Formation repérée : " + (", ".join(profil.formations) or "aucune"))
        st.subheader("Ce que vous cherchez (jamais déduit du CV)")
        postes = st.text_input("Postes visés, séparés par des virgules", ", ".join(profil.postes_vises),
                               placeholder="ex. développeur, programmeur, support, informatique")
        lieux = st.text_input("Lieux, séparés par des virgules", ", ".join(profil.lieux), placeholder="ex. Québec, Lévis")
        teletravail = st.checkbox("J'accepte le télétravail", value=profil.accepte_teletravail)
        types = [TOUS, STAGES, EMPLOIS]
        type_recherche = st.radio("Je cherche", types, index=types.index(profil.type_recherche), horizontal=True)
        if st.form_submit_button("Enregistrer mon profil", type="primary"):
            nouveau = Profil(competences=competences + [c for c in liste_de_texte(autres) if c not in competences],
                             langues=langues, formations=profil.formations, postes_vises=liste_de_texte(postes),
                             lieux=liste_de_texte(lieux), accepte_teletravail=teletravail,
                             type_recherche=type_recherche)
            sauvegarder_profil(nouveau, texte_cv, nom)
            st.session_state.pop("cv_importe", None)
            st.rerun()

    if texte_cv:
        with st.expander("Texte lu dans le CV (pour vérifier la lecture)"):
            st.text(texte_cv)
    if enregistre and st.button("Effacer mon CV et mon profil de l'application"):
        effacer_profil()
        st.session_state.pop("cv_importe", None)
        st.rerun()


def onglet_classement(offres: list[dict], favoris: dict, enregistre: dict | None) -> None:
    if not enregistre:
        st.info("Enregistrez d'abord votre profil dans l'onglet « 👤 Mon CV ».")
        return
    profil = Profil.depuis_dict(enregistre["profil"])
    classement = classer(offres, profil)
    st.markdown("**Comment le score est calculé (sur 100)** : compétences en commun (50), poste visé dans le titre "
                "(20), stage ou emploi (10), lieu ou télétravail (10), récence (10). Un critère **inconnu** vaut la "
                "moitié de ses points : ni bonus, ni pénalité.")
    a_developper = competences_a_developper(classement)
    if a_developper:
        st.markdown("**Compétences demandées par vos 20 meilleures offres, absentes de votre CV** : "
                    + ", ".join(f"{nom} ({n})" for nom, n in a_developper))
    nombre = st.slider("Nombre d'offres affichées", 5, max(5, len(classement)), min(20, max(5, len(classement))))
    for offre, corr in classement[:nombre]:
        with st.container(border=True):
            gauche, droite = st.columns([5, 1])
            with gauche:
                st.markdown(f"**{titre_affiche(offre)}**")
                st.caption(ligne_infos(offre))
                st.progress(corr.score / 100, text=f"Score : {corr.score} / 100"
                            + ("" if corr.fiable else " (fiabilité faible : compétences de l'offre inconnues)"))
                st.markdown("\n".join(f"- {r}" for r in corr.raisons))
                if corr.manquantes:
                    st.markdown("À développer : " + " ".join(f"`{c}`" for c in corr.manquantes))
                for alerte in corr.alertes:
                    st.warning(alerte)
            with droite:
                est_favori = offre["id"] in favoris
                if st.button("★ Retirer" if est_favori else "☆ Favori", key=f"classement-fav-{offre['id']}",
                             use_container_width=True):
                    basculer_favori(offre["id"], est_favori)
                    st.rerun()
                st.link_button("Voir l'offre ↗", offre["url"], use_container_width=True)


# --- Page --------------------------------------------------------------------------------------------

def main() -> None:
    preparer_base()
    offres, favoris, derniere, historique, profil = charger()

    st.title("💼 Assistant de recherche d'emploi")
    st.caption("Offres en informatique au Québec et au Canada, sur 5 sources : "
               + ", ".join(NOMS_SOURCES.values()) + ".")

    filtres = barre_laterale(offres)
    zone_actualisation()

    onglets = st.tabs(["🔎 Offres", "👤 Mon CV", "🎯 Classement", f"⭐ Favoris ({len(favoris)})", "📊 Collecte"])
    with onglets[0]:
        onglet_offres(offres, favoris, filtres)
    with onglets[1]:
        onglet_cv(profil)
    with onglets[2]:
        onglet_classement(offres, favoris, profil)
    with onglets[3]:
        onglet_favoris(offres, favoris)
    with onglets[4]:
        onglet_collecte(derniere, historique)


main()

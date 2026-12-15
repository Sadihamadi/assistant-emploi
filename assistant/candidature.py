"""Aide à la candidature pour une offre choisie : adéquation, conseils pour le CV, lettre, contrôle anti-invention.

Tout part de deux sources de faits, et seulement d'elles :
- le **CV** (texte importé et profil vérifié par l'utilisateur) ;
- l'**offre** (titre, entreprise, lieu, compétences demandées).

Règle d'or : on n'ajoute jamais une compétence, une expérience ou un diplôme que le CV ne contient pas.
Une compétence demandée mais absente du CV est présentée comme « à apprendre », jamais comme acquise.
``verifier`` contrôle tout texte produit (par les règles ou par l'IA) avant que l'utilisateur l'utilise.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from datetime import date

from assistant.classement import Correspondance, correspondance
from assistant.collecte.commun import sans_accents
from assistant.cv import FORMATIONS, Profil
from assistant.recherche import NOMS_SOURCES, est_un_stage
from assistant.traitement.competences import detecter_competences

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
        "novembre", "décembre"]
# Phrases où une compétence est citée sans être revendiquée (« je n'ai pas encore utilisé Docker »).
SANS_REVENDICATION = re.compile(
    r"\b(?:pas\s+encore|n'ai\s+(?:pas|jamais)|me\s+former|apprendre|decouvrir|approfondir|not\s+yet|"
    r"eager\s+to\s+learn|willing\s+to\s+learn)\b")
ANNEES_EXPERIENCE = re.compile(r"\b(\d+)\s*(?:\+\s*)?(?:ans?|annees?|years?)\s+(?:d'|of\s+)?(?:experience)\b")
# « Étudiant(e) » seulement si le CV le dit (validation du 2026-12-15 : une diplômée d'AEC était
# présentée comme « étudiante » parce que son CV contenait un diplôme).
EST_ETUDIANT = re.compile(r"\b(?:etudiant|etudiante|finissant|finissante|en\s+cours)\b")
LIGNE_LISTE = re.compile(r"^\s*(?:langages?|cadriciels?|frameworks?|outils?|bases?\s+de\s+donnees|competences?|"
                         r"technologies?|logiciels?|systemes?)\s*:", re.I)


@dataclass
class Identite:
    """Coordonnées tapées par l'utilisateur pour la lettre (jamais extraites du CV, jamais publiées)."""

    nom: str = ""
    courriel: str = ""
    telephone: str = ""
    ville: str = ""
    feminin: bool = False


@dataclass
class Conseil:
    titre: str
    detail: str


@dataclass
class Adequation:
    """Bilan CV-offre affiché avant la lettre."""

    correspondance: Correspondance
    points_forts: list[str] = field(default_factory=list)
    a_ameliorer: list[str] = field(default_factory=list)
    preuves: dict[str, list[str]] = field(default_factory=dict)   # compétence → lignes du CV qui la montrent


# --- Petites règles de français --------------------------------------------------------------------

def de(mot: str) -> str:
    """« de » ou « d' » selon la première lettre : « poste d'analyste », « poste de technicien »."""
    return "d'" if sans_accents(mot[:1]) in "aeiouyh" and mot else "de "


# --- Lecture du CV ----------------------------------------------------------------------------------

def lignes_du_cv(texte_cv: str | None) -> list[str]:
    """Lignes du CV, en recollant une phrase coupée sur deux lignes par la mise en page :
    « …base SQLite, » + « interface Streamlit… » → une seule ligne."""
    lignes: list[str] = []
    for brute in (texte_cv or "").splitlines():
        ligne = brute.strip(" -•\t")
        if not ligne:
            continue
        if lignes and lignes[-1][-1:] in ",;(" or (lignes and ligne[:1].islower() and lignes[-1][-1:] not in ".:!?"):
            lignes[-1] = f"{lignes[-1]} {ligne}"
        else:
            lignes.append(ligne)
    return lignes


def _mot_dans(ligne: str, mot: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(sans_accents(mot))}(?!\w)", sans_accents(ligne)) is not None


def preuves_dans_cv(texte_cv: str | None, competences: list[str], maximum: int = 2) -> dict[str, list[str]]:
    """Pour chaque compétence, les lignes du CV (projets, expériences) où elle apparaît.

    Les lignes de simple liste (« Langages : Python, SQL… ») ne prouvent rien : elles sont écartées.
    """
    lignes = [l for l in lignes_du_cv(texte_cv) if len(l) > 25]
    lignes = [l for l in lignes if not LIGNE_LISTE.match(sans_accents(l)) and len(detecter_competences(l)) < 5]
    return {c: [l for l in lignes if _mot_dans(l, c)][:maximum] for c in competences
            if any(_mot_dans(l, c) for l in lignes)}


def lignes_de_projets(texte_cv: str | None, competences: list[str], maximum: int = 3) -> list[str]:
    """Lignes du CV à mettre en avant pour cette offre, sans doublon, dans l'ordre du CV."""
    vues: list[str] = []
    for lignes in preuves_dans_cv(texte_cv, competences, maximum).values():
        vues += [l for l in lignes if l not in vues]
    return vues[:maximum]


# --- Adéquation et conseils -------------------------------------------------------------------------

def analyser(offre: dict, profil: Profil, texte_cv: str | None, aujourd_hui: date | None = None) -> Adequation:
    """Points forts et points à améliorer du CV pour cette offre."""
    corr = correspondance(offre, profil, aujourd_hui)
    preuves = preuves_dans_cv(texte_cv, corr.communes)
    forts, ameliorer = [], []
    for c in corr.communes:
        forts.append(f"{c} : demandé par l'offre et présent dans votre CV"
                     + (" (avec un exemple concret)" if c in preuves else ""))
    if corr.points.get("poste"):
        forts.append("Le titre du poste correspond à un poste que vous visez")
    if corr.points.get("lieu"):
        forts.append("Le lieu (ou le télétravail) vous convient")
    for c in corr.manquantes:
        ameliorer.append(f"{c} : demandé par l'offre, absent de votre CV")
    for c in corr.communes:
        if c not in preuves:
            ameliorer.append(f"{c} : seulement listé dans votre CV ; aucun projet ni emploi ne le montre")
    ameliorer += corr.alertes
    if not corr.fiable:
        ameliorer.append("La description de l'offre n'a pas été collectée : lisez l'offre originale avant de postuler")
    return Adequation(correspondance=corr, points_forts=forts, a_ameliorer=ameliorer, preuves=preuves)


def est_etudiant(texte_cv: str | None) -> bool:
    """Le CV dit-il que la personne étudie encore (« étudiant », « finissant », « en cours ») ?"""
    return EST_ETUDIANT.search(sans_accents(texte_cv or "")) is not None


def ligne_profil(offre: dict, profil: Profil, identite: Identite, communes: list[str],
                 texte_cv: str | None = None) -> str:
    """Phrase d'accroche du CV, adaptée à l'offre, faite uniquement de faits du profil."""
    e = "e" if identite.feminin else ""
    statut = f"Étudiant{e} en informatique" if est_etudiant(texte_cv) else f"Candidat{e} en informatique"
    nature = "un stage" if est_un_stage(offre) else "un poste"
    titre = offre["titre"].lower()
    phrase = f"{statut} à la recherche d'{nature} {de(titre)}{titre}."
    if communes:
        phrase += f" Compétences clés pour ce poste : {', '.join(communes[:4])}."
    return phrase


def conseils_cv(offre: dict, profil: Profil, texte_cv: str | None, identite: Identite,
                adequation: Adequation) -> list[Conseil]:
    """Suggestions concrètes pour adapter le CV à cette offre (rien n'est ajouté à la place de l'utilisateur)."""
    corr = adequation.correspondance
    conseils = [Conseil("Phrase d'accroche (en haut du CV)",
                        ligne_profil(offre, profil, identite, corr.communes, texte_cv))]
    if corr.communes:
        autres = [c for c in profil.competences if c not in corr.communes]
        conseils.append(Conseil(
            "Ordre des compétences",
            f"Placez en premier celles que l'offre demande : {', '.join(corr.communes)}."
            + (f" Puis les autres : {', '.join(autres)}." if autres else "")))
    projets = lignes_de_projets(texte_cv, corr.communes)
    if projets:
        conseils.append(Conseil("Projets et expériences à mettre en avant",
                                "Ces lignes de votre CV montrent les compétences demandées ; placez-les en premier "
                                "dans leur section : " + " | ".join(f"« {p} »" for p in projets)))
    for c in corr.manquantes:
        conseils.append(Conseil(
            f"Compétence demandée : {c}",
            f"Si vous avez déjà utilisé {c} (cours, projet, emploi), ajoutez-le en précisant où. Sinon, ne l'ajoutez "
            "pas : l'employeur peut vous poser la question en entrevue. Mentionnez plutôt dans la lettre que vous "
            "êtes prêt(e) à l'apprendre."))
    if est_un_stage(offre):
        conseils.append(Conseil("Stage", "Indiquez vos dates de disponibilité pour le stage et votre date de fin "
                                         "d'études, en haut du CV."))
    for alerte in corr.alertes:
        conseils.append(Conseil("Attention", alerte))
    return conseils


# --- Lettre de motivation (par règles) --------------------------------------------------------------

def date_en_lettres(jour: date) -> str:
    return f"{jour.day}{'er' if jour.day == 1 else ''} {MOIS[jour.month - 1]} {jour.year}"


def _liste_francaise(elements: list[str]) -> str:
    if len(elements) <= 1:
        return "".join(elements)
    return ", ".join(elements[:-1]) + " et " + elements[-1]


def lettre(offre: dict, profil: Profil, texte_cv: str | None, identite: Identite,
           aujourd_hui: date | None = None) -> str:
    """Lettre de motivation construite par règles, à partir des seuls faits du CV et de l'offre."""
    jour = aujourd_hui or date.today()
    e = "e" if identite.feminin else ""
    corr = correspondance(offre, profil, jour)
    communes, manquantes = corr.communes[:4], corr.manquantes[:2]
    titre = offre["titre"].lower()
    entreprise = offre.get("entreprise")
    source = NOMS_SOURCES.get(offre.get("source", ""), offre.get("source", ""))
    stage = est_un_stage(offre)

    entete = [x for x in (identite.nom, identite.ville, identite.courriel, identite.telephone) if x.strip()]
    lieu_date = f"{identite.ville}, le {date_en_lettres(jour)}" if identite.ville.strip() else f"Le {date_en_lettres(jour)}"
    destinataire = [entreprise] if entreprise else []

    nature = "stage" if stage else "poste"
    intro = (f"Étudiant{e} en informatique, je vous présente ma candidature au {nature} {de(titre)}{titre}"
             if est_etudiant(texte_cv) else f"Je vous présente ma candidature au {nature} {de(titre)}{titre}")
    intro += f" chez {entreprise}" if entreprise else ""
    intro += f", offre publiée sur {source}." if source else "."

    if communes:
        competences = (f"Votre offre demande notamment {_liste_francaise(communes)}. "
                       f"Ce sont des compétences que j'ai déjà mises en pratique.")
        projets = lignes_de_projets(texte_cv, communes, maximum=2)
        if projets:
            competences += " J'ai par exemple travaillé sur : " + " ; ".join(f"« {p.rstrip('.')} »" for p in projets) + "."
    elif profil.competences:
        competences = (f"Je souhaite mettre au service de votre équipe mes compétences en "
                       f"{_liste_francaise(profil.competences[:4])}.")
    else:
        competences = "Je souhaite mettre mes compétences en informatique au service de votre équipe."

    motivation = []
    if manquantes:
        motivation.append(f"Je n'ai pas encore travaillé avec {_liste_francaise(manquantes)}, mais je suis "
                          f"prêt{e} à me former rapidement.")
    if stage:
        motivation.append("Ce stage serait pour moi l'occasion d'appliquer ma formation dans un vrai milieu de travail "
                          "et d'apprendre auprès de votre équipe.")
    if {"Français", "Anglais"} <= set(profil.langues):
        motivation.append("Je communique en français et en anglais.")

    fin = (f"Je serais heureu{'se' if identite.feminin else 'x'} de vous rencontrer pour discuter de ma candidature. "
           "Je vous remercie de l'attention portée à ma demande.")
    politesse = "Veuillez agréer, Madame, Monsieur, l'expression de mes salutations distinguées."

    blocs = ["\n".join(entete)] if entete else []
    blocs += [lieu_date]
    if destinataire:
        blocs.append("\n".join(destinataire))
    blocs += [f"Objet : candidature au {nature} {de(titre)}{titre}", "Madame, Monsieur,", intro, competences]
    if motivation:
        blocs.append(" ".join(motivation))
    blocs += [fin, politesse, identite.nom or "[Votre nom]"]
    return "\n\n".join(blocs)


# --- Contrôle anti-invention ------------------------------------------------------------------------

def _phrases(texte: str) -> list[str]:
    return [p for p in re.split(r"(?<=[.!?;])\s+|\n+", texte) if p.strip()]


def verifier(texte: str, profil: Profil, texte_cv: str | None) -> list[str]:
    """Problèmes trouvés dans un texte (lettre, CV) : ce qu'il affirme sans que le CV le contienne.

    - une compétence revendiquée, absente du profil et du CV (citée « à apprendre » : permis) ;
    - un nombre d'années d'expérience que le CV ne donne pas ;
    - un diplôme absent du CV.
    Liste vide = rien d'inventé n'a été trouvé.
    """
    problemes: list[str] = []
    connues = {sans_accents(c) for c in profil.competences + detecter_competences(texte_cv or "")}
    for phrase in _phrases(texte):
        simple = sans_accents(phrase).replace("’", "'")
        if SANS_REVENDICATION.search(simple):
            continue
        for c in detecter_competences(phrase):
            if sans_accents(c) not in connues:
                probleme = f"Compétence absente de votre CV : {c} (« {phrase.strip()[:90]} »)"
                if probleme not in problemes:
                    problemes.append(probleme)
    cv_simple = sans_accents(texte_cv or "").replace("’", "'")
    for nombre in ANNEES_EXPERIENCE.findall(sans_accents(texte).replace("’", "'")):
        if not re.search(rf"\b{nombre}\s*(?:\+\s*)?(?:ans?|annees?|years?)\b", cv_simple):
            problemes.append(f"« {nombre} ans d'expérience » : cette durée n'est pas dans votre CV")
    texte_simple = sans_accents(texte).replace("’", "'")
    for nom, motif in FORMATIONS.items():
        if motif.search(texte_simple) and nom not in profil.formations and not motif.search(cv_simple):
            problemes.append(f"Diplôme absent de votre CV : {nom}")
    return problemes


# --- Export Word ------------------------------------------------------------------------------------

def en_docx(texte: str, titre: str | None = None) -> bytes:
    """Document Word : un paragraphe par bloc séparé par une ligne vide (lignes simples gardées)."""
    from docx import Document
    from docx.shared import Pt

    document = Document()
    style = document.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)
    if titre:
        document.add_heading(titre, level=1)
    for bloc in texte.split("\n\n"):
        paragraphe = document.add_paragraph()
        for i, ligne in enumerate(bloc.split("\n")):
            if i:
                paragraphe.add_run().add_break()
            paragraphe.add_run(ligne)
    sortie = io.BytesIO()
    document.save(sortie)
    return sortie.getvalue()


def conseils_en_texte(offre: dict, adequation: Adequation, conseils: list[Conseil]) -> str:
    """Bilan et conseils en texte simple (pour l'export Word)."""
    corr = adequation.correspondance
    blocs = [f"Offre : {offre['titre']}" + (f" — {offre['entreprise']}" if offre.get("entreprise") else "")
             + f"\nScore de correspondance : {corr.score} / 100"]
    if adequation.points_forts:
        blocs.append("Points forts\n" + "\n".join(f"• {p}" for p in adequation.points_forts))
    if adequation.a_ameliorer:
        blocs.append("À améliorer\n" + "\n".join(f"• {p}" for p in adequation.a_ameliorer))
    blocs += [f"{c.titre}\n{c.detail}" for c in conseils]
    return "\n\n".join(blocs)

"""Classement des offres selon le profil : un score sur 100, expliqué critère par critère.

Le score est une somme de points, sans boîte noire :

| Critère | Points | Comment |
| --- | :-: | --- |
| Compétences | 50 | Part des compétences de l'offre que le CV possède (calculée sur au moins 3) |
| Poste visé | 20 | Un des postes visés apparaît dans le titre |
| Type (stage / emploi) | 10 | L'offre correspond au type recherché |
| Lieu | 10 | Un des lieux choisis, ou télétravail accepté |
| Récence | 10 | Publiée depuis moins de 30 jours (10), de 60 jours (5) |

Critère inconnu = **moitié des points** : ni bonus, ni pénalité. Exemple : si la description d'une offre
n'a pas été collectée, ses compétences sont inconnues et valent 25 sur 50 ; la fiabilité est alors
indiquée comme « faible ». (Essai écarté le 2026-12-07 : retirer le critère du calcul donnait 100 / 100
à une offre dont on ne connaissait que le titre, devant des offres bien documentées.)

Critère sans objet = retiré du calcul. Exemple : aucun poste visé indiqué dans le profil.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

from assistant.collecte.commun import sans_accents
from assistant.cv import Profil
from assistant.recherche import EMPLOIS, STAGES, est_un_stage
from assistant.traitement.nettoyage import age_jours

POINTS = {"competences": 50, "poste": 20, "type": 10, "lieu": 10, "recence": 10}
# Une ou deux compétences repérées ne suffisent pas à juger une offre : la part est calculée sur au moins 3.
# (Validation du 2026-12-15 : une offre où seule « Excel » était repérée obtenait 50 / 50.)
MIN_COMPETENCES = 3
DEMANDE_ANGLAIS = re.compile(r"\b(?:bilingue|bilingual|anglais|english)\b")
NIVEAU_AVANCE = re.compile(r"\b(?:senior|sr|lead|principal\w*|directeu\w*|director|chef|head|architecte|niveau\s*[23])\b")


@dataclass
class Correspondance:
    """Résultat du calcul pour une offre : score, détail des points et explications."""

    score: int                                            # sur 100
    points: dict[str, int | None] = field(default_factory=dict)   # None = critère inconnu
    communes: list[str] = field(default_factory=list)     # compétences de l'offre présentes dans le CV
    manquantes: list[str] = field(default_factory=list)   # compétences de l'offre absentes du CV
    raisons: list[str] = field(default_factory=list)
    alertes: list[str] = field(default_factory=list)
    fiable: bool = True                                   # False si les compétences de l'offre sont inconnues


def _contient(texte: str, mot: str) -> bool:
    """Mot (ou expression) présent dans le texte, sans accents ni majuscules, en mot entier."""
    mot = sans_accents(mot).strip()
    return bool(mot) and re.search(rf"(?<!\w){re.escape(mot)}(?!\w)", sans_accents(texte)) is not None


def _texte_offre(offre: dict) -> str:
    return " ".join(x for x in (offre.get("titre"), offre.get("description")) if x)


def correspondance(offre: dict, profil: Profil, aujourd_hui=None) -> Correspondance:
    """Calcule le score d'une offre pour ce profil, avec la raison de chaque point."""
    points: dict[str, int | None] = {}
    raisons: list[str] = []
    alertes: list[str] = []
    texte = _texte_offre(offre)

    # 1. Compétences : celles de l'offre que le CV possède. Une compétence ajoutée à la main dans le profil
    #    (hors de la liste connue) compte aussi si elle est écrite dans l'offre.
    du_cv = {sans_accents(c) for c in profil.competences}
    demandees = list(offre.get("competences") or [])
    deja_comptees = {sans_accents(c) for c in demandees}
    communes = [c for c in demandees if sans_accents(c) in du_cv]
    manquantes = [c for c in demandees if sans_accents(c) not in du_cv]
    ajoutees = [c for c in profil.competences if sans_accents(c) not in deja_comptees and _contient(texte, c)]
    communes += ajoutees
    total = len(demandees) + len(ajoutees)
    if total:
        points["competences"] = round(POINTS["competences"] * len(communes) / max(total, MIN_COMPETENCES))
        raisons.append(f"Compétences : {len(communes)} sur {total} en commun"
                       + (f" ({', '.join(communes)})" if communes else "")
                       + (f" ; peu de compétences repérées, calcul sur {MIN_COMPETENCES}" if total < MIN_COMPETENCES else ""))
    else:
        points["competences"] = None
        raisons.append("Compétences de l'offre inconnues (description non collectée ou trop vague)")

    # 2. Poste visé, cherché dans le titre.
    if profil.postes_vises:
        trouves = [p for p in profil.postes_vises if _contient(offre.get("titre") or "", p)]
        points["poste"] = POINTS["poste"] if trouves else 0
        raisons.append(f"Poste visé dans le titre : « {trouves[0]} »" if trouves else "Aucun poste visé dans le titre")

    # 3. Stage ou emploi.
    if profil.type_recherche in (STAGES, EMPLOIS):
        cherche_stage = profil.type_recherche == STAGES
        bon = est_un_stage(offre) == cherche_stage
        points["type"] = POINTS["type"] if bon else 0
        nature = "un stage" if est_un_stage(offre) else "un emploi"
        raisons.append(f"C'est {nature} : {'correspond' if bon else 'ne correspond pas'} à votre recherche")

    # 4. Lieu (ou télétravail).
    lieu, modalite = offre.get("lieu") or "", offre.get("modalite") or ""
    teletravail = "teletravail" in sans_accents(lieu + " " + modalite) or "remote" in sans_accents(lieu)
    if profil.lieux or profil.accepte_teletravail:
        if teletravail and profil.accepte_teletravail:
            points["lieu"] = POINTS["lieu"]
            raisons.append("Télétravail : accepté")
        elif not lieu:
            points["lieu"] = None
            raisons.append("Lieu inconnu")
        elif profil.lieux:
            trouve = next((l for l in profil.lieux if _contient(lieu, l)), None)
            points["lieu"] = POINTS["lieu"] if trouve else 0
            raisons.append(f"Lieu : {lieu}" + (" (dans vos lieux)" if trouve else " (hors de vos lieux)"))

    # 5. Récence.
    age = age_jours(offre.get("date_publication"), aujourd_hui)
    if age is None:
        points["recence"] = None
    else:
        points["recence"] = POINTS["recence"] if age <= 30 else POINTS["recence"] // 2 if age <= 60 else 0
        raisons.append(f"Publiée il y a {age} jour{'s' if age > 1 else ''}")

    # Alerte (sans points) : l'offre parle d'anglais ou de bilinguisme, le CV n'en dit rien.
    if DEMANDE_ANGLAIS.search(sans_accents(texte)) and "Anglais" not in profil.langues:
        alertes.append("L'offre mentionne l'anglais ou le bilinguisme : votre CV ne mentionne pas l'anglais.")

    if NIVEAU_AVANCE.search(sans_accents(offre.get("titre") or "")):
        alertes.append("Poste de niveau avancé (sénior, chef, niveau 2…) : souvent plusieurs années d'expérience exigées.")

    obtenus = sum(POINTS[c] / 2 if p is None else p for c, p in points.items())   # inconnu = moitié
    possibles = sum(POINTS[c] for c in points)
    score = round(100 * obtenus / possibles) if possibles else 0
    return Correspondance(score=score, points=points, communes=communes, manquantes=manquantes,
                          raisons=raisons, alertes=alertes, fiable=points.get("competences") is not None)


def classer(offres: list[dict], profil: Profil, aujourd_hui=None) -> list[tuple[dict, Correspondance]]:
    """Offres du domaine TI, de la meilleure à la moins bonne. À score égal : offre fiable, puis plus récente."""
    resultats = [(o, correspondance(o, profil, aujourd_hui)) for o in offres if o.get("pertinente_ti") is not False]
    resultats.sort(key=lambda paire: paire[0].get("date_publication") or "", reverse=True)
    resultats.sort(key=lambda paire: (paire[1].score, paire[1].fiable), reverse=True)
    return resultats


def competences_a_developper(classement: list[tuple[dict, Correspondance]], meilleures: int = 20,
                             nombre: int = 8) -> list[tuple[str, int]]:
    """Compétences absentes du CV les plus demandées parmi les ``meilleures`` offres du classement."""
    compteur = Counter(c for _, corr in classement[:meilleures] for c in corr.manquantes)
    return compteur.most_common(nombre)

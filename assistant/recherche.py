"""Recherche et filtres sur les offres (logique de l'interface, testable sans Streamlit).

Pourquoi filtrer en Python plutôt qu'en SQL : il y a quelques centaines d'offres au plus, et la recherche
par mots-clés doit ignorer les accents et les majuscules (« developpeur » trouve « Développeur »).
SQLite garde son rôle : stocker les offres, l'historique et les favoris.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import date

from assistant.collecte.commun import sans_accents
from assistant.traitement.nettoyage import JOURS_MAX, age_jours

NOMS_SOURCES = {
    "guichet-emplois": "Guichet-Emplois",
    "jobboom": "Jobboom",
    "jobillico": "Jobillico",
    "talent": "Talent.com",
    "remotive": "Remotive",
}
TOUS, STAGES, EMPLOIS = "Tous", "Stages", "Emplois"
TRI_DATE, TRI_PERTINENCE = "Plus récentes", "Pertinence (mots-clés)"


@dataclass
class Filtres:
    """Choix de l'utilisateur dans l'interface. Les valeurs par défaut montrent les offres TI actives."""

    mots: str = ""
    sources: list[str] = field(default_factory=list)          # vide = toutes
    lieu: str = ""                                             # texte cherché dans le lieu (ex. « Québec »)
    type_offre: str = TOUS                                     # Tous, Stages, Emplois
    modalites: list[str] = field(default_factory=list)        # vide = toutes
    competences: list[str] = field(default_factory=list)      # l'offre doit les avoir toutes
    publiees_depuis: int | None = None                         # jours ; None = sans limite
    inclure_hors_ti: bool = False
    masquer_anciennes: bool = False
    favoris_seulement: bool = False
    tri: str = TRI_DATE


def est_un_stage(offre: dict) -> bool:
    """Stage confirmé ou possible (voir ``traitement.competences.statut_stage``)."""
    return offre.get("statut_stage") in ("confirmed_stage", "possible_stage") or offre.get("est_stage") is True


def texte_cherchable(offre: dict) -> str:
    morceaux = [offre.get("titre"), offre.get("entreprise"), offre.get("lieu"), offre.get("description"),
                " ".join(offre.get("competences") or [])]
    return sans_accents(" ".join(m for m in morceaux if m))


def score_mots(offre: dict, mots: list[str]) -> int:
    """Pertinence simple : un mot trouvé dans le titre vaut 3, ailleurs 1. 0 si un mot manque."""
    titre, tout = sans_accents(offre.get("titre") or ""), texte_cherchable(offre)
    score = 0
    for mot in mots:
        if mot in titre:
            score += 3
        elif mot in tout:
            score += 1
        else:
            return 0
    return score


def filtrer(offres: list[dict], filtres: Filtres, favoris: set[str] | None = None,
            aujourd_hui: date | None = None) -> list[dict]:
    """Offres qui respectent tous les filtres, triées selon ``filtres.tri``."""
    favoris = favoris or set()
    mots = [sans_accents(m) for m in filtres.mots.split() if m.strip()]
    lieu = sans_accents(filtres.lieu.strip())
    voulues = {sans_accents(c) for c in filtres.competences}
    retenues: list[tuple[int, dict]] = []

    for offre in offres:
        if not filtres.inclure_hors_ti and offre.get("pertinente_ti") is False:
            continue
        if filtres.sources and offre.get("source") not in filtres.sources:
            continue
        if lieu and lieu not in sans_accents(offre.get("lieu") or ""):
            continue
        if filtres.type_offre == STAGES and not est_un_stage(offre):
            continue
        if filtres.type_offre == EMPLOIS and est_un_stage(offre):
            continue
        if filtres.modalites and offre.get("modalite") not in filtres.modalites:
            continue
        if voulues and not voulues <= {sans_accents(c) for c in offre.get("competences") or []}:
            continue
        age = age_jours(offre.get("date_publication"), aujourd_hui)
        if filtres.publiees_depuis is not None and (age is None or age > filtres.publiees_depuis):
            continue
        if filtres.masquer_anciennes and age is not None and age > JOURS_MAX:
            continue
        if filtres.favoris_seulement and offre["id"] not in favoris:
            continue
        score = score_mots(offre, mots) if mots else 0
        if mots and score == 0:
            continue
        retenues.append((score, offre))

    retenues.sort(key=lambda paire: paire[1].get("date_publication") or "", reverse=True)   # plus récentes
    if filtres.tri == TRI_PERTINENCE and mots:
        retenues.sort(key=lambda paire: paire[0], reverse=True)          # tri stable : date en 2e critère
    return [offre for _, offre in retenues]


def choix_possibles(offres: list[dict]) -> dict[str, list[str]]:
    """Valeurs proposées dans les listes de l'interface (sources, modalités, compétences les plus fréquentes)."""
    competences = Counter(c for o in offres for c in o.get("competences") or [])
    return {
        "sources": [s for s in NOMS_SOURCES if any(o.get("source") == s for o in offres)],
        "modalites": sorted({o["modalite"] for o in offres if o.get("modalite")}),
        "competences": [c for c, _ in competences.most_common()],
    }


def statistiques(offres: list[dict], aujourd_hui: date | None = None) -> dict[str, int]:
    """Chiffres affichés en haut de l'écran."""
    ages = [age_jours(o.get("date_publication"), aujourd_hui) for o in offres]
    return {
        "total": len(offres),
        "ti": sum(o.get("pertinente_ti") is not False for o in offres),
        "stages": sum(est_un_stage(o) for o in offres),
        "recentes": sum(a is not None and a <= 7 for a in ages),
        "anciennes": sum(a is not None and a > JOURS_MAX for a in ages),
    }


def anciennete_texte(date_publication: str | None, aujourd_hui: date | None = None) -> str:
    """« aujourd'hui », « hier », « il y a 5 jours », « il y a 3 mois » ou « date inconnue »."""
    age = age_jours(date_publication, aujourd_hui)
    if age is None:
        return "date inconnue"
    if age <= 0:
        return "aujourd'hui"
    if age == 1:
        return "hier"
    if age < 60:
        return f"il y a {age} jours"
    if age < 730:
        return f"il y a {age // 30} mois"
    return f"il y a {age // 365} ans"

"""Collecte des offres : un module par source, et le lancement de toutes les sources.

Chaque module de source expose ``collecter(client, pages, fiches) -> list[Offre]``.
``collecter_tout`` les lance l'une après l'autre : une source en panne (site refusé, réseau coupé,
page au format inattendu) n'arrête jamais les autres, et son état est noté dans le résultat.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone

import requests

from assistant.collecte import guichet_emplois, jobboom, jobillico, remotive, talent
from assistant.collecte.outils import Client
from assistant.modele import Offre

# Clé courte (option --sites) → (nom affiché, module). L'ordre sert aussi de priorité pour les doublons.
SOURCES = {
    "guichet": ("Guichet-Emplois", guichet_emplois),
    "jobboom": ("Jobboom", jobboom),
    "jobillico": ("Jobillico", jobillico),
    "talent": ("Talent.com", talent),
    "remotive": ("Remotive", remotive),
}

OK, VIDE, ERREUR = "ok", "vide", "erreur"


@dataclass
class ResultatSource:
    """Ce qu'a donné une source lors d'une collecte."""

    cle: str
    nom: str
    offres: list[Offre] = field(default_factory=list)
    erreur: str | None = None
    duree: float = 0.0

    @property
    def statut(self) -> str:
        """``ok``, ``vide`` (refus du site ou aucune offre) ou ``erreur`` (exception)."""
        if self.erreur:
            return ERREUR
        return OK if self.offres else VIDE

    @property
    def message(self) -> str:
        if self.erreur:
            return f"erreur : {self.erreur}"
        if not self.offres:
            return "0 offre : site indisponible, accès refusé ou aucun résultat"
        return f"{len(self.offres)} offres"


def message_court(erreur: Exception) -> str:
    """Message lisible pour l'utilisateur (les erreurs de « requests » font souvent 300 caractères)."""
    if isinstance(erreur, requests.Timeout):
        return "délai dépassé : le site ne répond pas"
    if isinstance(erreur, requests.ConnectionError):
        return "connexion impossible : pas d'Internet, ou site indisponible"
    texte = f"{type(erreur).__name__}: {erreur}"
    return texte if len(texte) <= 160 else texte[:157] + "…"


def lancer_source(cle: str, client: Client, pages: int = 1, fiches: int = 5) -> ResultatSource:
    """Lance une source. Toute exception est capturée et notée : les autres sources continuent."""
    nom, module = SOURCES[cle]
    print(f"\n=== {nom} ===")
    debut = time.monotonic()
    try:
        offres = module.collecter(client, pages=pages, fiches=fiches)
        return ResultatSource(cle, nom, offres, duree=time.monotonic() - debut)
    except Exception as erreur:                       # ex. réseau coupé, page au format inattendu
        print(f"Erreur : {message_court(erreur)}")
        return ResultatSource(cle, nom, erreur=message_court(erreur),
                              duree=time.monotonic() - debut)


def collecter_tout(client: Client, sites: list[str] | None = None, pages: int = 1,
                   fiches: int = 5) -> list[ResultatSource]:
    """Lance les sources demandées (toutes par défaut), dans l'ordre de ``SOURCES``."""
    cles = [c for c in SOURCES if sites is None or c in sites]
    return [lancer_source(cle, client, pages, fiches) for cle in cles]


def rapport(resultats: list[ResultatSource], debut: datetime | None = None) -> dict:
    """Rapport de collecte (enregistré en JSON et affiché dans l'application)."""
    return {
        "date": (debut or datetime.now(timezone.utc)).isoformat(timespec="seconds"),
        "sources": [
            {"cle": r.cle, "nom": r.nom, "statut": r.statut, "offres": len(r.offres),
             "descriptions": sum(o.description is not None for o in r.offres),
             "erreur": r.erreur, "duree_s": round(r.duree, 1)}
            for r in resultats
        ],
        "total": sum(len(r.offres) for r in resultats),
    }

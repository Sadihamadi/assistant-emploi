"""Nettoyage des offres, filtre « domaine informatique » et ancienneté.

- ``nettoyer`` : espaces superflus, texte vide → ``None``, province ramenée à un code (« , QC » → « QC »),
  date vérifiée (AAAA-MM-JJ). Rien n'est ajouté : on corrige la forme, jamais le fond.
- ``est_offre_ti`` : l'offre relève-t-elle de l'informatique ? Nécessaire, car la recherche
  « informatique » de Jobillico renvoie aussi des postes de mécanicien ou de vendeur (collecte du 2026-11-30).
  Idée reprise de l'équipe (filtre « vrai métier TI » d'Elvira, Hugo et Mamadou), règles réécrites.
- ``age_jours`` et ``est_ancienne`` : une offre publiée il y a plus de ``JOURS_MAX`` jours est signalée
  (Jobboom garde des offres de 2023). Idée reprise d'Elvira et de Mamadou (« fraîcheur »).
"""

from __future__ import annotations

import re
from datetime import date

from assistant.collecte.commun import espaces, sans_accents
from assistant.collecte.jsonld import province as code_province
from assistant.modele import Offre

JOURS_MAX = 60
DATE_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CHAMPS_TEXTE = ("titre", "source_partenaire", "entreprise", "lieu", "type_poste", "modalite", "salaire")

# Sources dont la recherche est déjà limitée au domaine TI par le site lui-même.
SOURCES_DEJA_TI = {
    "guichet-emplois": "recherche limitée aux 14 codes CNP du domaine TI",
    "remotive": "catégorie « Software Development » de l'API",
}

# Mots du titre qui désignent un métier TI (titre sans accents, en minuscules).
METIERS_TI = re.compile(
    r"\b(?:"
    r"informati\w*|logiciels?|software|programm\w*|developp\w*|developer|dev(?:ops|secops)?"
    r"|web|front[\s-]?end|back[\s-]?end|full[\s-]?stack|applications?\s+mobiles?"
    r"|ti|it|tic|technologies?\s+de\s+l'information|information\s+technology"
    r"|reseaux?|network|systemes?\s+d'information|administrat\w+\s+(?:de\s+)?(?:systemes?|reseaux?|bases?)"
    r"|bases?\s+de\s+donnees|(?:analyste|scientifique|ingenieur\w*)\s+(?:de|des)\s+donnees|data|database|sql|bi|intelligence\s+d'affaires"
    r"|cloud|infonuagi\w*|cyber\w*|securite\s+(?:informatique|de\s+l'information)|security"
    r"|soutien\s+technique|support\s+(?:technique|informatique|ti|it)|help\s*desk|service\s+desk"
    r"|analyste[\s-]programmeu\w*|architecte\s+(?:logiciel|de\s+solutions?|de\s+systemes?|cloud|ti|de\s+donnees)"
    r"|intelligence\s+artificielle|machine\s+learning|ia|ai|qa|assurance\s+qualite\s+logiciel\w*|test(?:eur|euse)?\s+logiciel\w*"
    r"|sre|scrum\s+master|ux|ui|ingenieur\w*\s+(?:logiciel|informatique|de\s+donnees)|engineer"
    r")\b"
)
# Titres qui contiennent un mot TI mais désignent un autre métier.
FAUX_AMIS = re.compile(r"\b(?:mechanical|civil|electrical|structural|chemical|sales)\s+engineer\b|\breseaux\s+sociaux\b"
                       r"|\b(?:representant|conseill|vendeu|directeu)\w*(?:\s*\(\w+\))?\s+(?:aux|des)\s+ventes\b")


def _vide_en_none(valeur: str | None) -> str | None:
    texte = espaces(valeur) if isinstance(valeur, str) else valeur
    return texte or None


def nettoyer(offre: Offre) -> Offre:
    """Corrige la forme de l'offre (en place) et la renvoie. Aucune valeur n'est ajoutée."""
    for nom in CHAMPS_TEXTE:
        setattr(offre, nom, _vide_en_none(getattr(offre, nom)))
    offre.titre = offre.titre or ""
    if offre.province:
        offre.province = code_province(offre.province.strip(" ,;"))
    if offre.date_publication and not DATE_ISO.match(offre.date_publication):
        offre.date_publication = None
    if isinstance(offre.description, str):
        offre.description = offre.description.strip() or None
    return offre


def est_offre_ti(offre: Offre) -> tuple[bool, str]:
    """(True ou False, raison). La raison s'affiche dans l'application pour expliquer le filtre."""
    if offre.source in SOURCES_DEJA_TI:
        return True, SOURCES_DEJA_TI[offre.source]
    titre = sans_accents(offre.titre or "").replace("’", "'")
    if FAUX_AMIS.search(titre):
        return False, "titre d'un autre métier (vente, ingénierie, réseaux sociaux)"
    trouve = METIERS_TI.search(titre)
    if trouve:
        return True, f"titre : « {trouve.group(0)} »"
    if len(offre.competences) >= 3:                     # titre vague, mais description très technique
        return True, f"compétences TI dans la description : {', '.join(offre.competences[:3])}"
    return False, "aucun mot du domaine TI dans le titre"


def age_jours(date_publication: str | None, aujourd_hui: date | None = None) -> int | None:
    """Nombre de jours depuis la publication. ``None`` si la date est inconnue."""
    if not date_publication:
        return None
    try:
        publiee = date.fromisoformat(date_publication)
    except ValueError:
        return None
    return ((aujourd_hui or date.today()) - publiee).days


def est_ancienne(date_publication: str | None, aujourd_hui: date | None = None, jours_max: int = JOURS_MAX) -> bool:
    """True si publiée il y a plus de ``jours_max`` jours. Date inconnue → False (on ne suppose rien)."""
    age = age_jours(date_publication, aujourd_hui)
    return age is not None and age > jours_max

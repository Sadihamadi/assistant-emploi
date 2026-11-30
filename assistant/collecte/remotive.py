"""Remotive : offres TI en télétravail par l'API publique (source 4).

Repris de l'équipe (projet jobs-insights) : l'API ``https://remotive.com/api/remote-jobs`` étudiée par
le prof (démo L3), Kandet, Hugo et Elvira ; filtre « ouvert au Canada » d'Elvira.

Conditions de Remotive respectées :
- **au plus 4 appels par jour** : un seul appel par collecte, gardé 24 h dans le cache (``outils.Client``) ;
- **attribution** : la source « Remotive » et le lien vers l'offre d'origine sont toujours conservés.

Règles « rien d'inventé » :
- une offre est gardée seulement si le lieu demandé est ouvert à un candidat au Canada
  (« Canada », « North America », « Worldwide »…) ; les autres (ex. « USA only », « Europe ») sont écartées ;
- ``province`` reste vide : un poste en télétravail n'est pas « au Québec » ;
- ``lieu`` reprend le texte de Remotive : « Télétravail (Canada) ».

Lancé par collecter.py :
    python collecter.py --sites remotive
"""

from __future__ import annotations

import json
import re
from urllib.parse import urlencode

from assistant.collecte.commun import date_iso, espaces, est_un_stage, html_vers_texte
from assistant.collecte.outils import AccesRefuse, Client
from assistant.modele import Offre

SOURCE = "remotive"
API_URL = "https://remotive.com/api/remote-jobs"
CATEGORIE = "software-dev"                          # catégorie « Software Development » de l'API

# Lieux ouverts à un candidat qui vit au Canada (texte de « candidate_required_location »).
LIEUX_OUVERTS_AU_CANADA = re.compile(
    r"\b(?:canada|quebec|québec|montreal|montréal|toronto|north\s+america|americas|worldwide|anywhere)\b", re.I)

TYPES_POSTE = {
    "full_time": "Temps plein",
    "part_time": "Temps partiel",
    "contract": "Contrat",
    "freelance": "Pigiste",
    "internship": "Stage",
}


def url_api(categorie: str = CATEGORIE, recherche: str | None = None) -> str:
    """URL de l'API : toute la catégorie en un seul appel (Remotive renvoie toutes les offres actives)."""
    parametres = {"category": categorie}
    if recherche:
        parametres["search"] = recherche
    return f"{API_URL}?{urlencode(parametres)}"


def ouvert_au_canada(lieu: str | None) -> bool:
    """« Canada », « USA, Canada », « Worldwide » → True ; « USA only », « Europe », vide → False."""
    return bool(lieu and LIEUX_OUVERTS_AU_CANADA.search(lieu))


def lire_offre(job: dict) -> Offre | None:
    """Un élément de ``jobs`` → ``Offre``. ``None`` si l'offre n'est pas exploitable (sans id, titre ou lien)."""
    identifiant, titre, url = job.get("id"), espaces(str(job.get("title") or "")), str(job.get("url") or "")
    if not identifiant or not titre or not url:
        return None
    lieu = espaces(str(job.get("candidate_required_location") or ""))
    type_brut = str(job.get("job_type") or "").strip().lower()
    salaire = espaces(str(job.get("salary") or "")) or None
    return Offre(
        id=f"rem-{identifiant}",
        source=SOURCE,
        titre=titre,
        url=url,
        entreprise=espaces(str(job.get("company_name") or "")) or None,
        lieu=f"Télétravail ({lieu})" if lieu else "Télétravail",
        date_publication=date_iso(job.get("publication_date")),
        type_poste=TYPES_POSTE.get(type_brut),
        modalite="Télétravail",
        est_stage=True if type_brut == "internship" else est_un_stage(titre),
        salaire=salaire,
        description=html_vers_texte(job.get("description")),
    )


def lire_api(texte: str) -> tuple[list[Offre], int]:
    """Réponse JSON de l'API → (offres ouvertes au Canada, nombre d'offres écartées pour le lieu).

    Lève ``ValueError`` si la réponse n'est pas le JSON attendu (ex. page d'erreur HTML).
    """
    try:
        document = json.loads(texte)
    except json.JSONDecodeError as erreur:
        raise ValueError(f"réponse Remotive illisible (JSON attendu) : {erreur}") from None
    jobs = document.get("jobs") if isinstance(document, dict) else None
    if not isinstance(jobs, list):
        raise ValueError("réponse Remotive inattendue : la liste « jobs » est absente")

    offres, ecartees, vus = [], 0, set()
    for job in jobs:
        if not isinstance(job, dict):
            continue
        if not ouvert_au_canada(job.get("candidate_required_location")):
            ecartees += 1
            continue
        offre = lire_offre(job)
        if offre and offre.id not in vus:
            offres.append(offre)
            vus.add(offre.id)
    return offres, ecartees


def collecter(client: Client, pages: int = 1, fiches: int = 0, categorie: str = CATEGORIE) -> list[Offre]:
    """Un seul appel à l'API (``pages`` et ``fiches`` ne servent pas : la description est déjà incluse).

    S'arrête proprement (sans exception) si l'API refuse l'accès (401, 403, 429).
    """
    try:
        texte = client.telecharger(url_api(categorie))
    except AccesRefuse as refus:
        print(refus)
        return []
    offres, ecartees = lire_api(texte)
    print(f"API : {len(offres)} offres ouvertes au Canada ({ecartees} écartées : lieu hors Canada)")
    return offres

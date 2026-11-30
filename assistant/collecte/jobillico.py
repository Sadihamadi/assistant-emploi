"""Jobillico : offres TI au Québec, recherche HTML puis fiches JSON-LD (source 5).

Repris de l'équipe (projet jobs-insights) :
- Mamadou et Hugo : URL de recherche ``/recherche-emploi?skwd=…&scty=…`` et pagination ``ipg`` ;
- Hugo et Elvira : variantes des liens d'offres et lecture du bloc JSON-LD ``JobPosting`` de la fiche.

Différences volontaires :
- ``User-Agent`` honnête (``outils.Client``) : on ne se fait pas passer pour un navigateur ;
- délai de 3 s, cache 24 h, arrêt propre sur 401, 403 et 429 ;
- rien d'inventé : pas de « Québec » ni de « QC » par défaut, la fiche dit ce qu'elle dit
  (lecture partagée avec Jobboom et Talent.com : ``jsonld.champs_jobposting``).

Seules les offres dont la fiche a été ouverte ont un lieu, une entreprise et une description :
la page de recherche ne sert qu'à trouver les liens (et le titre, s'il est dans le lien).

Lancé par collecter.py :
    python collecter.py --sites jobillico --pages 1 --fiches 10
"""

from __future__ import annotations

import re
from urllib.parse import urlencode, urljoin, urlsplit

from bs4 import BeautifulSoup

from assistant.collecte.commun import espaces
from assistant.collecte.jsonld import champs_jobposting, jobposting
from assistant.collecte.outils import AccesRefuse, Client
from assistant.modele import Offre

SOURCE = "jobillico"
BASE_URL = "https://www.jobillico.com"
URL_RECHERCHE = BASE_URL + "/recherche-emploi"
MOT_CLE = "informatique"
LIEU = "Québec, QC"
PARAM_PAGE = "ipg"
# Chemins des fiches vus par l'équipe (français et anglais).
CHEMINS_OFFRE = ("/offre-d-emploi/", "/offre-emploi/", "/job-offer/", "/voir-offre/")
NUMERO = re.compile(r"/(\d{5,})/?$")


def url_recherche(page: int = 1, mot_cle: str = MOT_CLE, lieu: str = LIEU) -> str:
    parametres = {"skwd": mot_cle, "scty": lieu}
    if page > 1:
        parametres[PARAM_PAGE] = str(page)
    return f"{URL_RECHERCHE}?{urlencode(parametres)}"


def nettoyer_lien(href: str) -> str:
    """Lien absolu sans paramètres de suivi (``?ji_visitsrc=…``) ni ancre."""
    return urljoin(BASE_URL, urlsplit(href).path)


def identifiant(url: str) -> str | None:
    """« …/solutions-levis/programmeur/17550001 » → « ji-17550001 ». ``None`` si aucun numéro."""
    trouve = NUMERO.search(urlsplit(url).path)
    return f"ji-{trouve.group(1)}" if trouve else None


def lire_resultats(html: str) -> list[Offre]:
    """Page de recherche → offres (id, url, titre si le lien le donne). Liens en double ignorés."""
    soup = BeautifulSoup(html, "html.parser")
    offres: dict[str, Offre] = {}
    for lien in soup.find_all("a", href=True):
        href = str(lien["href"])
        if not any(chemin in href for chemin in CHEMINS_OFFRE):
            continue
        url = nettoyer_lien(href)
        ident = identifiant(url)
        if ident is None:
            continue
        titre = espaces(lien.get_text(" ")) or None
        if ident in offres:                          # même offre : lien image puis lien texte
            offres[ident].titre = offres[ident].titre or titre
            continue
        offres[ident] = Offre(id=ident, source=SOURCE, titre=titre or "", url=url)
    return list(offres.values())


def lire_fiche(html: str) -> dict:
    """Fiche → champs présents dans son JSON-LD ``JobPosting`` (dictionnaire vide si absent)."""
    job = jobposting(html)
    return champs_jobposting(job) if job else {}


def completer(offre: Offre, champs: dict) -> None:
    """La fiche fait foi : ses valeurs remplacent celles de la page de recherche."""
    for nom, valeur in champs.items():
        if valeur is not None and hasattr(offre, nom):
            setattr(offre, nom, valeur)


def collecter(client: Client, pages: int = 1, fiches: int = 10,
              mot_cle: str = MOT_CLE, lieu: str = LIEU) -> list[Offre]:
    """Lit jusqu'à ``pages`` pages de résultats, puis ouvre les ``fiches`` premières fiches.

    S'arrête à une page vide ou sans nouvelle offre, et proprement si le site refuse l'accès.
    Une offre sans titre (ni dans le lien ni dans la fiche) est retirée.
    """
    offres: list[Offre] = []
    vus: set[str] = set()
    for page in range(1, pages + 1):
        try:
            html = client.telecharger(url_recherche(page, mot_cle, lieu))
        except AccesRefuse as refus:
            print(refus)
            break
        nouvelles = [o for o in lire_resultats(html) if o.id not in vus]
        print(f"Page {page} : {len(nouvelles)} offres")
        if not nouvelles:
            break
        offres += nouvelles
        vus.update(o.id for o in nouvelles)

    for i, offre in enumerate(offres[:fiches], start=1):
        try:
            completer(offre, lire_fiche(client.telecharger(offre.url)))
            print(f"  Fiche {i}/{min(fiches, len(offres))} : {offre.titre}")
        except AccesRefuse as refus:
            print(refus)
            break
        except Exception as erreur:                  # une fiche illisible n'arrête pas les autres
            print(f"  Fiche ignorée ({offre.url}) : {erreur}")
    return [o for o in offres if o.titre]

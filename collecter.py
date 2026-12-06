"""Collecte des offres sur les 5 sources, traitement et enregistrement (mécanisme d'actualisation).

Usage (depuis la racine du projet) :
    python collecter.py                                  # 5 sources, 1 page, 5 fiches par source
    python collecter.py --sites guichet remotive --pages 2 --fiches 10
    python collecter.py --sans-cache                     # retélécharge tout (le cache dure 24 h)
    python collecter.py --respecter-robots               # lit et applique robots.txt
    python collecter.py --depuis-brut                    # sans Internet : retraite donnees/brut/

Étapes : collecte (donnees/brut/) → traitement (nettoyage, doublons, compétences, stage, domaine TI)
→ base SQLite (donnees/offres.db, historique) → jeu de données publié (donnees/offres.json).

Produit :
    donnees/brut/offres_<source>.json     les offres de chaque source, telles que collectées
    donnees/brut/rapport_collecte.json    l'état de chaque source (ok, vide, erreur), le nombre d'offres
    donnees/offres.db                     la base de l'application (non publiée, recréée au besoin)
    donnees/offres.json                   les offres actives, traitées (publié dans le dépôt)

Une source refusée (401, 403, 429) ou en erreur n'arrête pas les autres. Code de sortie : 0 si au moins
une offre a été collectée, 1 sinon.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from assistant import stockage
from assistant.collecte import OK, SOURCES, ResultatSource, collecter_tout, rapport
from assistant.collecte.outils import Client
from assistant.modele import exporter_json, lire_json
from assistant.traitement import traiter

DOSSIER_DONNEES = Path(__file__).resolve().parent / "donnees"
DOSSIER_BRUT = DOSSIER_DONNEES / "brut"


def afficher_resume(infos: dict) -> None:
    print("\n=== Résumé de la collecte ===")
    print(f"{'Source':<17}{'Offres':>7}{'Descriptions':>14}  État")
    for s in infos["sources"]:
        etat = s["statut"] if not s["erreur"] else f"erreur : {s['erreur']}"
        print(f"{s['nom']:<17}{s['offres']:>7}{s['descriptions']:>14}  {etat}")
    print(f"Total : {infos['total']} offres")


def lire_brut(dossier: Path, sites: list[str] | None = None) -> list[ResultatSource]:
    """Relit les fichiers de donnees/brut/ comme si on venait de collecter (aucun réseau)."""
    resultats = []
    for cle, (nom, _) in SOURCES.items():
        chemin = dossier / f"offres_{cle}.json"
        if (sites is None or cle in sites) and chemin.exists():
            resultats.append(ResultatSource(cle, nom, lire_json(chemin)))
    return resultats


def date_du_brut(dossier: Path) -> datetime | None:
    """Date de la collecte d'origine, lue dans rapport_collecte.json (``None`` si absente)."""
    try:
        infos = json.loads((dossier / "rapport_collecte.json").read_text(encoding="utf-8"))
        return datetime.fromisoformat(infos["date"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def enregistrer(resultats: list[ResultatSource], infos: dict, base: Path, export: Path) -> None:
    """Traitement puis base SQLite et jeu de données publié."""
    toutes = [o for r in resultats for o in r.offres]
    uniques, bilan_doublons = traiter(toutes)
    sources_ok = {o.source for r in resultats if r.statut == OK for o in r.offres}
    connexion = stockage.connecter(base)
    try:
        bilan = stockage.enregistrer(connexion, uniques, sources_ok, date=infos["date"], rapport=infos)
        stockage.exporter_json(connexion, export)
        actives = stockage.lister(connexion)
    finally:
        connexion.close()

    print("\n=== Traitement ===")
    print(f"{bilan_doublons.offres_recues} offres reçues, {bilan_doublons.doublons} doublons fusionnés "
          f"→ {len(uniques)} offres uniques")
    for exemple in bilan_doublons.exemples[:5]:
        print(f"  doublon : {exemple}")
    hors_ti = [o for o in uniques if o.pertinente_ti is False]
    print(f"Domaine TI : {len(uniques) - len(hors_ti)} offres, {len(hors_ti)} hors TI (gardées, masquées par défaut)")
    print(f"Compétences repérées dans {sum(bool(o.competences) for o in uniques)} offres ; "
          f"stages confirmés ou possibles : {sum(o.statut_stage != 'not_indicated' for o in uniques)}")
    print(f"Base : {bilan}")
    print(f"Offres actives dans la base : {len(actives)}")
    print(f"Jeu de données : {export}")


def main(arguments: list[str] | None = None) -> int:
    analyseur = argparse.ArgumentParser(description="Collecte les offres TI sur les 5 sources.")
    analyseur.add_argument("--sites", nargs="+", choices=list(SOURCES), help="sources à lancer (défaut : toutes)")
    analyseur.add_argument("--pages", type=int, default=1, help="pages de résultats par source (défaut : 1)")
    analyseur.add_argument("--fiches", type=int, default=5, help="fiches à ouvrir par source (défaut : 5)")
    analyseur.add_argument("--sans-cache", action="store_true", help="ignorer le cache disque")
    analyseur.add_argument("--respecter-robots", action="store_true", help="lire et appliquer robots.txt")
    analyseur.add_argument("--depuis-brut", action="store_true",
                           help="ne rien télécharger : retraiter les fichiers déjà présents dans donnees/brut/")
    analyseur.add_argument("--dossier", type=Path, default=DOSSIER_BRUT, help="dossier des fichiers bruts")
    analyseur.add_argument("--base", type=Path, default=stockage.BASE_PAR_DEFAUT, help="base SQLite")
    analyseur.add_argument("--export", type=Path, default=DOSSIER_DONNEES / "offres.json",
                           help="jeu de données publié")
    args = analyseur.parse_args(arguments)

    if hasattr(sys.stdout, "reconfigure"):              # accents corrects dans la console Windows
        sys.stdout.reconfigure(encoding="utf-8")

    debut = datetime.now(timezone.utc)
    if args.depuis_brut:
        resultats = lire_brut(args.dossier, args.sites)
        infos = rapport(resultats, date_du_brut(args.dossier) or debut)
    else:
        options = {"respecter_robots": args.respecter_robots}
        if args.sans_cache:
            options["cache_dossier"] = None
        resultats = collecter_tout(Client(**options), args.sites, args.pages, args.fiches)
        args.dossier.mkdir(parents=True, exist_ok=True)
        for r in resultats:
            if r.offres:                                 # on ne remplace pas un bon fichier par un vide
                exporter_json(r.offres, args.dossier / f"offres_{r.cle}.json")
        infos = rapport(resultats, debut)
        (args.dossier / "rapport_collecte.json").write_text(
            json.dumps(infos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    afficher_resume(infos)
    if not infos["total"]:
        print("Aucune offre : la base n'est pas modifiée.")
        return 1
    enregistrer(resultats, infos, args.base, args.export)
    return 0


if __name__ == "__main__":
    sys.exit(main())

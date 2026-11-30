"""Collecte des offres sur les 5 sources (mécanisme d'actualisation documenté).

Usage (depuis la racine du projet) :
    python collecter.py                                  # 5 sources, 1 page, 5 fiches par source
    python collecter.py --sites guichet remotive --pages 2 --fiches 10
    python collecter.py --sans-cache                     # retélécharge tout (le cache dure 24 h)
    python collecter.py --respecter-robots               # lit et applique robots.txt

Produit, dans donnees/brut/ :
    offres_<source>.json     les offres de chaque source, telles que collectées
    rapport_collecte.json    l'état de chaque source (ok, vide, erreur), le nombre d'offres, la durée

Une source refusée (401, 403, 429) ou en erreur n'arrête pas les autres. Code de sortie : 0 si au moins
une offre a été collectée, 1 sinon.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from assistant.collecte import SOURCES, collecter_tout, rapport
from assistant.collecte.outils import Client
from assistant.modele import exporter_json

DOSSIER_BRUT = Path(__file__).resolve().parent / "donnees" / "brut"


def afficher_resume(infos: dict) -> None:
    print("\n=== Résumé de la collecte ===")
    print(f"{'Source':<17}{'Offres':>7}{'Descriptions':>14}  État")
    for s in infos["sources"]:
        etat = s["statut"] if not s["erreur"] else f"erreur : {s['erreur']}"
        print(f"{s['nom']:<17}{s['offres']:>7}{s['descriptions']:>14}  {etat}")
    print(f"Total : {infos['total']} offres")


def main(arguments: list[str] | None = None) -> int:
    analyseur = argparse.ArgumentParser(description="Collecte les offres TI sur les 5 sources.")
    analyseur.add_argument("--sites", nargs="+", choices=list(SOURCES), help="sources à lancer (défaut : toutes)")
    analyseur.add_argument("--pages", type=int, default=1, help="pages de résultats par source (défaut : 1)")
    analyseur.add_argument("--fiches", type=int, default=5, help="fiches à ouvrir par source (défaut : 5)")
    analyseur.add_argument("--sans-cache", action="store_true", help="ignorer le cache disque")
    analyseur.add_argument("--respecter-robots", action="store_true", help="lire et appliquer robots.txt")
    analyseur.add_argument("--dossier", type=Path, default=DOSSIER_BRUT, help="dossier des fichiers produits")
    args = analyseur.parse_args(arguments)

    if hasattr(sys.stdout, "reconfigure"):              # accents corrects dans la console Windows
        sys.stdout.reconfigure(encoding="utf-8")

    debut = datetime.now(timezone.utc)
    options = {"respecter_robots": args.respecter_robots}
    if args.sans_cache:
        options["cache_dossier"] = None
    resultats = collecter_tout(Client(**options), args.sites, args.pages, args.fiches)

    args.dossier.mkdir(parents=True, exist_ok=True)
    for r in resultats:
        if r.offres:                                     # on ne remplace pas un bon fichier par un vide
            exporter_json(r.offres, args.dossier / f"offres_{r.cle}.json")
    infos = rapport(resultats, debut)
    (args.dossier / "rapport_collecte.json").write_text(
        json.dumps(infos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    afficher_resume(infos)
    print(f"Fichiers : {args.dossier}")
    return 0 if infos["total"] else 1


if __name__ == "__main__":
    sys.exit(main())

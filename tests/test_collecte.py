"""Tests hors ligne du lancement des 5 sources (assistant.collecte) et de collecter.py."""

import json
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import collecter
from assistant import collecte
from assistant.collecte import jobillico as jl
from assistant.collecte import remotive as rem
from assistant.modele import Offre
from tests.aides import FauxClient, fixture


def faux_module(offres=None, exception=None):
    def collecter_(client, pages, fiches):
        if exception:
            raise exception
        return offres or []
    return SimpleNamespace(collecter=collecter_)


def offre(i, source="guichet-emplois"):
    return Offre(id=f"x-{i}", source=source, titre=f"Poste {i}", url=f"https://exemple.ca/{i}", description="texte")


class TestCollecterTout(unittest.TestCase):
    def lancer(self, sources, **options):
        with mock.patch.dict(collecte.SOURCES, sources, clear=True), redirect_stdout(StringIO()):
            return collecte.collecter_tout(object(), **options)

    def test_cinq_sources_enregistrees(self):
        self.assertEqual(list(collecte.SOURCES), ["guichet", "jobboom", "jobillico", "talent", "remotive"])
        for nom, module in collecte.SOURCES.values():
            self.assertTrue(callable(module.collecter), nom)

    def test_une_source_en_panne_n_arrete_pas_les_autres(self):
        resultats = self.lancer({
            "a": ("Source A", faux_module([offre(1), offre(2)])),
            "b": ("Source B", faux_module(exception=ConnectionError("réseau coupé"))),
            "c": ("Source C", faux_module([])),
        })
        self.assertEqual([r.statut for r in resultats], ["ok", "erreur", "vide"])
        self.assertIn("réseau coupé", resultats[1].erreur)
        self.assertEqual(len(resultats[0].offres), 2)

    def test_messages_d_erreur_courts(self):
        import requests
        self.assertIn("connexion impossible", collecte.message_court(requests.ConnectionError("x" * 400)))
        self.assertIn("délai dépassé", collecte.message_court(requests.Timeout()))
        self.assertLessEqual(len(collecte.message_court(ValueError("y" * 400))), 160)

    def test_choix_des_sites_dans_l_ordre_des_sources(self):
        resultats = self.lancer({"a": ("A", faux_module([offre(1)])), "b": ("B", faux_module([offre(2)]))},
                                sites=["b"])
        self.assertEqual([r.cle for r in resultats], ["b"])

    def test_rapport(self):
        resultats = self.lancer({"a": ("A", faux_module([offre(1)])), "b": ("B", faux_module(exception=ValueError("x")))})
        infos = collecte.rapport(resultats)
        self.assertEqual(infos["total"], 1)
        self.assertEqual([s["statut"] for s in infos["sources"]], ["ok", "erreur"])
        self.assertEqual(infos["sources"][0]["descriptions"], 1)

    def test_vraies_sources_avec_fixtures(self):
        """Bout en bout, sans réseau : Remotive et Jobillico avec leurs vraies fonctions de lecture."""
        client = FauxClient({rem.url_api(): fixture("rem_api.json"), jl.url_recherche(1): fixture("jl_resultats.html")})
        with redirect_stdout(StringIO()):
            resultats = collecte.collecter_tout(client, sites=["jobillico", "remotive"], fiches=0)
        self.assertEqual([(r.cle, len(r.offres)) for r in resultats], [("jobillico", 3), ("remotive", 2)])


class TestScriptCollecter(unittest.TestCase):
    def lancer(self, sources, arguments=()):
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        with mock.patch.dict(collecte.SOURCES, sources, clear=True), \
             mock.patch.object(collecter, "SOURCES", sources), \
             mock.patch.object(collecter, "Client") as faux_client, redirect_stdout(StringIO()) as sortie:
            code = collecter.main(list(arguments) + ["--dossier", dossier.name,
                                                      "--base", str(Path(dossier.name) / "offres.db"),
                                                      "--export", str(Path(dossier.name) / "offres.json")])
        return code, Path(dossier.name), sortie.getvalue(), faux_client

    def test_fichiers_produits(self):
        code, dossier, sortie, _ = self.lancer({"a": ("A", faux_module([offre(1)])), "b": ("B", faux_module([]))})
        self.assertEqual(code, 0)
        self.assertTrue((dossier / "offres_a.json").exists())
        self.assertFalse((dossier / "offres_b.json").exists())        # pas de fichier vide
        infos = json.loads((dossier / "rapport_collecte.json").read_text(encoding="utf-8"))
        self.assertEqual([s["statut"] for s in infos["sources"]], ["ok", "vide"])
        self.assertIn("Résumé de la collecte", sortie)

    def test_code_1_si_aucune_offre(self):
        code, dossier, sortie, _ = self.lancer({"a": ("A", faux_module(exception=RuntimeError("panne")))})
        self.assertEqual(code, 1)
        self.assertFalse((dossier / "offres.db").exists())            # base non modifiée
        self.assertIn("la base n'est pas modifiée", sortie)

    def test_base_et_jeu_de_donnees(self):
        offres = [offre(1), offre(2), Offre(id="x-3", source="jobillico", titre="Mécanicien", url="https://x/3")]
        code, dossier, sortie, _ = self.lancer({"a": ("A", faux_module(offres))})
        self.assertEqual(code, 0)
        document = json.loads((dossier / "offres.json").read_text(encoding="utf-8"))
        self.assertEqual(document["nombre"], 3)
        self.assertIn("3 nouvelles", sortie)
        self.assertIn("1 hors TI", sortie)

    def test_depuis_brut_sans_reseau(self):
        sources = {"a": ("A", faux_module([offre(1), offre(2)]))}
        _, dossier, _, _ = self.lancer(sources)                            # 1re collecte → donnees/brut
        with mock.patch.dict(collecte.SOURCES, sources, clear=True), mock.patch.object(collecter, "SOURCES", sources), \
             mock.patch.object(collecter, "collecter_tout") as reseau, redirect_stdout(StringIO()) as sortie:
            code = collecter.main(["--depuis-brut", "--dossier", str(dossier), "--base", str(dossier / "offres.db"),
                                   "--export", str(dossier / "offres.json")])
        self.assertEqual(code, 0)
        reseau.assert_not_called()
        self.assertIn("2 déjà connues", sortie.getvalue())
        infos = json.loads((dossier / "rapport_collecte.json").read_text(encoding="utf-8"))
        with sqlite3.connect(dossier / "offres.db") as base:
            dates = [ligne[0] for ligne in base.execute("SELECT date FROM collectes")]
        self.assertEqual(dates, [infos["date"], infos["date"]])          # date de la collecte d'origine

    def test_options_du_client(self):
        _, _, _, faux_client = self.lancer({"a": ("A", faux_module([offre(1)]))}, ["--sans-cache", "--respecter-robots"])
        self.assertEqual(faux_client.call_args.kwargs, {"respecter_robots": True, "cache_dossier": None})


if __name__ == "__main__":
    unittest.main()

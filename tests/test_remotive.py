"""Tests hors ligne de la source Remotive (API JSON)."""

import json
import unittest
from contextlib import redirect_stdout
from io import StringIO

from assistant.collecte import remotive as rem
from tests.aides import FauxClient, fixture


class TestLecture(unittest.TestCase):
    def setUp(self):
        self.offres, self.ecartees = rem.lire_api(fixture("rem_api.json"))
        self.par_id = {o.id: o for o in self.offres}

    def test_seules_les_offres_ouvertes_au_canada(self):
        self.assertEqual(sorted(self.par_id), ["rem-2001001", "rem-2001003"])
        self.assertEqual(self.ecartees, 2)                 # « USA only » et « Europe »

    def test_doublon_et_offre_sans_lien_ignores(self):
        self.assertEqual(len(self.offres), 2)

    def test_champs_de_l_offre(self):
        o = self.par_id["rem-2001001"]
        self.assertEqual((o.source, o.titre, o.entreprise), ("remotive", "Python Developer", "Exemple Logiciel Inc."))
        self.assertEqual(o.url, "https://remotive.com/remote-jobs/software-dev/python-developer-2001001")
        self.assertEqual((o.date_publication, o.type_poste, o.modalite), ("2026-11-27", "Temps plein", "Télétravail"))
        self.assertEqual(o.lieu, "Télétravail (Canada)")
        self.assertEqual(o.salaire, "$80k - $95k")
        self.assertIn("Django and SQL", o.description)
        self.assertNotIn("<", o.description)

    def test_rien_d_invente(self):
        o = self.par_id["rem-2001001"]
        self.assertIsNone(o.province)                      # télétravail : pas « QC » par défaut
        self.assertIsNone(o.est_stage)                     # rien n'indique un stage
        self.assertIsNone(self.par_id["rem-2001003"].salaire)   # salaire vide → None

    def test_stage_selon_le_type(self):
        o = self.par_id["rem-2001003"]
        self.assertTrue(o.est_stage)
        self.assertEqual(o.type_poste, "Stage")

    def test_lieux(self):
        for lieu, attendu in [("Canada", True), ("USA, Canada", True), ("Worldwide", True),
                              ("North America", True), ("USA only", False), ("Europe", False), ("", False), (None, False)]:
            with self.subTest(lieu=lieu):
                self.assertIs(rem.ouvert_au_canada(lieu), attendu)

    def test_reponse_illisible(self):
        with self.assertRaisesRegex(ValueError, "illisible"):
            rem.lire_api("<html>Erreur 502</html>")
        with self.assertRaisesRegex(ValueError, "jobs"):
            rem.lire_api(json.dumps({"message": "quota"}))


class TestCollecter(unittest.TestCase):
    def collecter(self, client):
        with redirect_stdout(StringIO()) as sortie:
            offres = rem.collecter(client, pages=3, fiches=10)
        return offres, sortie.getvalue()

    def test_un_seul_appel(self):
        client = FauxClient({rem.url_api(): fixture("rem_api.json")})
        offres, sortie = self.collecter(client)
        self.assertEqual(len(offres), 2)
        self.assertEqual(client.demandes, ["https://remotive.com/api/remote-jobs?category=software-dev"])
        self.assertIn("2 écartées", sortie)

    def test_refus_arret_propre(self):
        offres, sortie = self.collecter(FauxClient({}, refus={rem.url_api()}))
        self.assertEqual(offres, [])
        self.assertIn("Cloudflare", sortie)


if __name__ == "__main__":
    unittest.main()

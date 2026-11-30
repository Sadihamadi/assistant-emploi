"""Tests hors ligne de la source Jobillico (recherche HTML + fiches JSON-LD)."""

import unittest
from contextlib import redirect_stdout
from io import StringIO

from assistant.collecte import jobillico as jl
from tests.aides import FauxClient, fixture

FICHE_ACCEO = "https://www.jobillico.com/fr/offre-d-emploi/acceo/technicien-en-informatique/17557089"


class TestResultats(unittest.TestCase):
    def setUp(self):
        self.offres = jl.lire_resultats(fixture("jl_resultats.html"))

    def test_liens_d_offres_seulement_sans_double(self):
        self.assertEqual([o.id for o in self.offres], ["ji-17550001", "ji-17557089", "ji-17560000"])

    def test_lien_nettoye(self):
        self.assertEqual(self.offres[0].url,
                         "https://www.jobillico.com/fr/offre-d-emploi/solutions-levis/programmeur/17550001")
        self.assertEqual(self.offres[1].url, FICHE_ACCEO)

    def test_titre_du_lien(self):
        self.assertEqual(self.offres[0].titre, "Programmeur")      # lien image vide, puis lien texte
        self.assertEqual(self.offres[1].titre, "Technicien en informatique")

    def test_rien_d_invente_avant_la_fiche(self):
        o = self.offres[0]
        self.assertEqual(o.source, "jobillico")
        self.assertIsNone(o.lieu)
        self.assertIsNone(o.province)
        self.assertIsNone(o.entreprise)

    def test_url_de_recherche(self):
        self.assertEqual(jl.url_recherche(1), "https://www.jobillico.com/recherche-emploi?skwd=informatique&scty=Qu%C3%A9bec%2C+QC")
        self.assertTrue(jl.url_recherche(2).endswith("&ipg=2"))

    def test_identifiant(self):
        self.assertEqual(jl.identifiant(FICHE_ACCEO), "ji-17557089")
        self.assertIsNone(jl.identifiant("https://www.jobillico.com/fr/offre-d-emploi/x/poste"))


class TestFiche(unittest.TestCase):
    def test_champs_jsonld(self):
        champs = jl.lire_fiche(fixture("jl_fiche.html"))
        self.assertEqual(champs["titre"], "Technicien(ne) en informatique")
        self.assertEqual(champs["entreprise"], "ACCEO Solutions")
        self.assertEqual(champs["province"], "QC")
        self.assertEqual(champs["date_publication"], "2026-11-24")
        self.assertIn("Windows", champs["description"])
        self.assertNotIn("&lt;", champs["description"])          # HTML encodé deux fois, bien relu
        self.assertIn("60 000", champs["salaire"])

    def test_fiche_sans_jsonld(self):
        self.assertEqual(jl.lire_fiche(fixture("jl_fiche_sans_jsonld.html")), {})


class TestCollecter(unittest.TestCase):
    def collecter(self, client, **options):
        with redirect_stdout(StringIO()) as sortie:
            offres = jl.collecter(client, **options)
        return offres, sortie.getvalue()

    def test_recherche_puis_fiches(self):
        client = FauxClient({jl.url_recherche(1): fixture("jl_resultats.html"), FICHE_ACCEO: fixture("jl_fiche.html")})
        offres, _ = self.collecter(client, pages=1, fiches=2)
        par_id = {o.id: o for o in offres}
        self.assertEqual(len(offres), 3)
        self.assertEqual(par_id["ji-17557089"].entreprise, "ACCEO Solutions")    # fiche ouverte
        self.assertIsNone(par_id["ji-17560000"].entreprise)                       # 3e fiche non ouverte
        self.assertEqual(client.demandes.count(FICHE_ACCEO), 1)

    def test_arret_quand_la_page_suivante_n_apporte_rien(self):
        page = fixture("jl_resultats.html")
        client = FauxClient({jl.url_recherche(1): page, jl.url_recherche(2): page})
        offres, _ = self.collecter(client, pages=5, fiches=0)
        self.assertEqual(len(offres), 3)
        self.assertNotIn(jl.url_recherche(3), client.demandes)

    def test_refus_des_la_recherche(self):
        offres, sortie = self.collecter(FauxClient({}, refus={jl.url_recherche(1)}), pages=2, fiches=5)
        self.assertEqual(offres, [])
        self.assertIn("Cloudflare", sortie)

    def test_fiche_en_erreur_n_arrete_pas_les_autres(self):
        client = FauxClient({jl.url_recherche(1): fixture("jl_resultats.html"), FICHE_ACCEO: fixture("jl_fiche.html")},
                            erreurs={"https://www.jobillico.com/fr/offre-d-emploi/solutions-levis/programmeur/17550001"})
        offres, sortie = self.collecter(client, pages=1, fiches=2)
        self.assertIn("Fiche ignorée", sortie)
        self.assertEqual({o.id: o for o in offres}["ji-17557089"].entreprise, "ACCEO Solutions")


if __name__ == "__main__":
    unittest.main()

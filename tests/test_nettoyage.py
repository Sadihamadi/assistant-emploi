"""Tests hors ligne du nettoyage, du filtre « domaine TI » et de l'ancienneté."""

import unittest
from datetime import date

from assistant.modele import Offre
from assistant.traitement.nettoyage import age_jours, est_ancienne, est_offre_ti, nettoyer


def offre(titre="Technicien en informatique", source="jobillico", **champs):
    return Offre(id="x-1", source=source, titre=titre, url="https://exemple.ca/1", **champs)


class TestNettoyer(unittest.TestCase):
    def test_espaces_et_textes_vides(self):
        o = nettoyer(offre(titre="  Programmeur   Web ", entreprise="  ", lieu=" Québec  (QC) ", salaire=""))
        self.assertEqual(o.titre, "Programmeur Web")
        self.assertIsNone(o.entreprise)
        self.assertEqual(o.lieu, "Québec (QC)")
        self.assertIsNone(o.salaire)

    def test_province_ramenee_a_un_code(self):
        self.assertEqual(nettoyer(offre(province=", QC")).province, "QC")
        self.assertEqual(nettoyer(offre(province="Quebec")).province, "QC")
        self.assertIsNone(nettoyer(offre(province="Différentes régions")).province)

    def test_date_invalide_retiree(self):
        self.assertEqual(nettoyer(offre(date_publication="2026-11-30")).date_publication, "2026-11-30")
        self.assertIsNone(nettoyer(offre(date_publication="il y a 3 jours")).date_publication)

    def test_rien_n_est_ajoute(self):
        o = nettoyer(offre())
        self.assertIsNone(o.entreprise)
        self.assertIsNone(o.province)
        self.assertIsNone(o.date_publication)


class TestDomaineTI(unittest.TestCase):
    def test_titres_ti(self):
        for titre in ["Technicien en informatique", "Programmeur(se)-analyste", "Chef.fe d'équipe TI",
                      "Développeur Full Stack", "Technicien support informatique niveau 1",
                      "Spécialiste/développeur en IA", "Administrateur de systèmes", "Analyste de données",
                      "Software Engineer", "Data Analyst"]:
            with self.subTest(titre=titre):
                self.assertTrue(est_offre_ti(offre(titre))[0])

    def test_titres_hors_ti_vus_le_2026_11_30(self):
        for titre in ["Mécanicien d'autobus et camion", "Conseiller (ère) aux ventes",
                      "Représentant(e) aux ventes internes / Solutions informatiques",
                      "Responsable des médias numériques", "Gestionnaire des réseaux sociaux",
                      "Mécanicien d'équipement mobile", "Préposé à la saisie de données", "Mechanical Engineer"]:
            with self.subTest(titre=titre):
                self.assertFalse(est_offre_ti(offre(titre))[0])

    def test_sources_deja_limitees_au_domaine_ti(self):
        ok, raison = est_offre_ti(offre("architecte de systèmes commerciaux", source="guichet-emplois"))
        self.assertTrue(ok)
        self.assertIn("CNP", raison)
        self.assertTrue(est_offre_ti(offre("Product Owner", source="remotive"))[0])

    def test_titre_vague_mais_description_technique(self):
        o = offre("Analyste intermédiaire", competences=["Python", "SQL", "Azure"])
        ok, raison = est_offre_ti(o)
        self.assertTrue(ok)
        self.assertIn("Python", raison)

    def test_raison_toujours_donnee(self):
        ok, raison = est_offre_ti(offre("Mécanicien"))
        self.assertFalse(ok)
        self.assertTrue(raison)


class TestAnciennete(unittest.TestCase):
    AUJOURD_HUI = date(2026, 12, 6)

    def test_age(self):
        self.assertEqual(age_jours("2026-11-30", self.AUJOURD_HUI), 6)
        self.assertIsNone(age_jours(None, self.AUJOURD_HUI))
        self.assertIsNone(age_jours("pas une date", self.AUJOURD_HUI))

    def test_ancienne_apres_60_jours(self):
        self.assertTrue(est_ancienne("2023-10-25", self.AUJOURD_HUI))        # vraie offre Jobboom jb-3132854
        self.assertFalse(est_ancienne("2026-11-01", self.AUJOURD_HUI))
        self.assertFalse(est_ancienne(None, self.AUJOURD_HUI))                # date inconnue : on ne suppose rien


if __name__ == "__main__":
    unittest.main()

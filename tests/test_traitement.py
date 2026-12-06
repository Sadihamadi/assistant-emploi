"""Tests hors ligne du traitement complet : nettoyer → regrouper → enrichir."""

import unittest

from assistant.modele import Offre
from assistant.traitement import traiter


class TestTraiter(unittest.TestCase):
    def test_chaine_complete(self):
        guichet = Offre(id="ge-1", source="guichet-emplois", titre="développeur Web/développeuse Web",
                        url="https://www.guichetemplois.gc.ca/1", source_partenaire="Talent.com",
                        entreprise="ACME inc.", lieu="Québec (QC)", province=", QC")
        talent = Offre(id="tc-1", source="talent", titre="Développeur Web", url="https://ca.talent.com/1",
                       entreprise="ACME", lieu="Québec, QC", province="QC",
                       description="Stage rémunéré. Vous utiliserez Python, Django et SQL.")
        vendeur = Offre(id="ji-1", source="jobillico", titre="Conseiller (ère) aux ventes", url="https://jobillico/1")
        uniques, bilan = traiter([guichet, talent, vendeur])

        self.assertEqual(bilan.doublons, 1)                       # même offre, deux diffuseurs
        fusion = next(o for o in uniques if o.doublons)
        self.assertEqual(fusion.province, "QC")                   # « , QC » nettoyé avant la comparaison
        self.assertEqual(fusion.competences, ["Django", "Python", "SQL"])   # détectées sur l'offre fusionnée
        self.assertEqual(fusion.statut_stage, "possible_stage")
        self.assertTrue(fusion.pertinente_ti)

        vente = next(o for o in uniques if o.id == "ji-1")
        self.assertFalse(vente.pertinente_ti)
        self.assertEqual(vente.statut_stage, "not_indicated")
        self.assertEqual(vente.competences, [])

    def test_stage_dans_le_titre(self):
        (o,), _ = traiter([Offre(id="jb-1", source="jobboom", titre="Stagiaire en développement", url="u")])
        self.assertEqual(o.statut_stage, "confirmed_stage")
        self.assertTrue(o.est_stage)


if __name__ == "__main__":
    unittest.main()

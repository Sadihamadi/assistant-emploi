"""Tests hors ligne de regroupement.py (doublons), repris de mon livrable 3."""

import unittest

from assistant.modele import Offre
from assistant.traitement.regroupement import (empreinte, entreprise_normalisee, fusionner, nb_champs_remplis, regrouper,
                          titre_normalise, ville_normalisee)


def ge(numero, **champs):
    return Offre(id=f"ge-{numero}", source="guichet-emplois", titre=champs.pop("titre", "développeur Web/développeuse Web"),
                 url=f"https://www.guichetemplois.gc.ca/rechercheemplois/offredemploi/{numero}", **champs)


def tc(numero, **champs):
    return Offre(id=f"tc-{numero}", source="talent", titre=champs.pop("titre", "Développeur Web"),
                 url=f"https://ca.talent.com/fr/view?id={numero}", **champs)


def jb(numero, **champs):
    return Offre(id=f"jb-{numero}", source="jobboom", titre=champs.pop("titre", "Développeur Web"),
                 url=f"https://www.jobboom.com/fr/offre-emploi/x_p{numero}", **champs)


class TestNormalisation(unittest.TestCase):
    def test_titre(self):
        self.assertEqual(titre_normalise("développeur Web/développeuse Web"), "developpeur web")
        self.assertEqual(titre_normalise("  DÉVELOPPEUR   web! "), "developpeur web")

    def test_entreprise_sans_forme_juridique(self):
        self.assertEqual(entreprise_normalisee("Mewlogic Inc."), "mewlogic")
        self.assertEqual(entreprise_normalisee("Groupe Exemple ltée"), "groupe exemple")

    def test_ville(self):
        for lieu in ("Québec City (QC)", "Québec (QC)", "Québec, QC", "QUEBEC"):
            with self.subTest(lieu=lieu):
                self.assertEqual(ville_normalisee(lieu), "quebec")
        self.assertEqual(ville_normalisee("Lévis (QC)"), "levis")

    def test_empreinte_incomplete(self):
        self.assertIsNone(empreinte(tc(1, entreprise="Mewlogic", lieu=None)))
        self.assertIsNone(empreinte(tc(1, entreprise=None, lieu="Québec (QC)")))


class TestFusion(unittest.TestCase):
    def test_garde_la_plus_complete_et_comble_les_trous(self):
        liste = ge(1, entreprise="Mewlogic Inc.", lieu="Québec (QC)", salaire="43,27 $ de l'heure",
                   source_partenaire="Talent.com")
        fiche = tc(9, entreprise="Mewlogic", lieu="Québec City (QC)", latitude=46.8, longitude=-71.2,
                   description="Texte", type_poste="Temps plein", competences=["Python"])
        fusion = fusionner(liste, fiche)
        self.assertIs(fusion, fiche)                            # plus de champs remplis
        self.assertEqual(fusion.salaire, "43,27 $ de l'heure")  # comblé depuis le Guichet
        self.assertEqual(fusion.lieu, "Québec City (QC)")       # valeur gardée, pas écrasée
        self.assertIsNone(fusion.source_partenaire)             # pas recopié : décrit l'annonce du Guichet
        self.assertEqual(fusion.doublons, ["ge-1"])

    def test_rien_n_est_invente(self):
        fusion = fusionner(tc(1, entreprise="A", lieu="Québec"), tc(2, entreprise="A", lieu="Québec"))
        self.assertIsNone(fusion.salaire)
        self.assertIsNone(fusion.est_stage)

    def test_competences_reunies_sans_double(self):
        a = tc(1, competences=["Python", "SQL"])
        b = jb(2, competences=["SQL", "Docker"])
        self.assertEqual(fusionner(a, b).competences, ["Python", "SQL", "Docker"])

    def test_a_egalite_la_premiere_est_gardee(self):
        a = ge(1, entreprise="A", lieu="Québec (QC)")
        b = tc(2, entreprise="A", lieu="Québec (QC)")
        self.assertIs(fusionner(a, b), a)

    def test_nb_champs_remplis(self):
        self.assertEqual(nb_champs_remplis(tc(1)), 4)            # id, source, titre, url


class TestRegrouper(unittest.TestCase):
    def test_meme_id(self):
        uniques, bilan = regrouper([tc(1, entreprise="A"), tc(1, salaire="20 $")])
        self.assertEqual(len(uniques), 1)
        self.assertEqual(uniques[0].salaire, "20 $")
        self.assertEqual(bilan.doublons_meme_id, 1)

    def test_offre_talent_reprise_par_le_guichet(self):
        offres = [
            ge(50612345, titre="stagiaire en programmation informatique", entreprise="Studio Nord",
               lieu="Québec (QC)", source_partenaire="Talent.com"),
            tc(640918690502021004, titre="Stagiaire en programmation informatique", entreprise="Studio Nord inc.",
               lieu="Québec City (QC)", description="Texte complet", latitude=46.8),
        ]
        uniques, bilan = regrouper(offres)
        self.assertEqual(len(uniques), 1)
        self.assertEqual(uniques[0].id, "tc-640918690502021004")
        self.assertEqual(uniques[0].doublons, ["ge-50612345"])
        self.assertEqual(bilan.doublons_empreinte, 1)
        self.assertEqual(bilan.exemples, ["tc-640918690502021004 = ge-50612345"])

    def test_meme_diffuseur_numeros_differents_pas_fusionnes(self):
        """Jobboom publie deux fois « Développeur Web » chez le même employeur : deux vrais postes."""
        uniques, bilan = regrouper([jb(1, entreprise="A", lieu="Québec (QC)"),
                                    jb(2, entreprise="A", lieu="Québec (QC)")])
        self.assertEqual(len(uniques), 2)
        self.assertEqual(bilan.doublons, 0)

    def test_guichet_meme_partenaire_pas_fusionne_partenaires_differents_fusionnes(self):
        a = ge(1, entreprise="A", lieu="Laval (QC)", source_partenaire="Jobillico")
        b = ge(2, entreprise="A", lieu="Laval (QC)", source_partenaire="Jobillico")
        c = ge(3, entreprise="A", lieu="Laval (QC)")                        # publiée sur le Guichet lui-même
        uniques, _ = regrouper([a, b, c])
        self.assertEqual([o.id for o in uniques], ["ge-1", "ge-2"])          # c fusionnée avec a
        self.assertEqual(uniques[0].doublons, ["ge-3"])

    def test_sans_entreprise_pas_de_fusion(self):
        uniques, _ = regrouper([ge(1, lieu="Québec (QC)"), tc(2, lieu="Québec (QC)")])
        self.assertEqual(len(uniques), 2)

    def test_chaine_de_trois_sources(self):
        offres = [ge(1, entreprise="A", lieu="Québec (QC)", source_partenaire="Talent.com"),
                  jb(2, entreprise="A", lieu="Québec (QC)", salaire="50 000 $"),
                  tc(3, entreprise="A", lieu="Québec City (QC)", description="D")]
        uniques, bilan = regrouper(offres)
        self.assertEqual(len(uniques), 1)
        self.assertEqual(sorted([uniques[0].id, *uniques[0].doublons]), ["ge-1", "jb-2", "tc-3"])
        self.assertEqual(uniques[0].salaire, "50 000 $")
        self.assertEqual(bilan.doublons, 2)

    def test_ordre_de_premiere_apparition(self):
        uniques, _ = regrouper([tc(1, titre="B"), jb(2, titre="A"), ge(3, titre="C")])
        self.assertEqual([o.id for o in uniques], ["tc-1", "jb-2", "ge-3"])


if __name__ == "__main__":
    unittest.main()

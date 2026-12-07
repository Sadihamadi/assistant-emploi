"""Tests hors ligne de la recherche et des filtres (assistant.recherche)."""

import unittest
from datetime import date

from assistant.recherche import (EMPLOIS, STAGES, TRI_PERTINENCE, Filtres, anciennete_texte, choix_possibles,
                                 filtrer, statistiques)

AUJOURD_HUI = date(2026, 12, 7)


def offre(i, **champs):
    base = {"id": f"x-{i}", "source": "jobboom", "titre": f"Poste {i}", "url": f"https://x/{i}", "entreprise": None,
            "lieu": None, "modalite": None, "description": None, "competences": [], "date_publication": None,
            "statut_stage": "not_indicated", "est_stage": None, "pertinente_ti": True}
    base.update(champs)
    return base


OFFRES = [
    offre(1, titre="Développeur Python", lieu="Québec (QC)", competences=["Python", "SQL"],
          date_publication="2026-12-05", modalite="Hybride"),
    offre(2, titre="Technicien informatique", lieu="Lévis (QC)", description="Soutien Windows et réseau",
          competences=["Windows"], date_publication="2026-11-20", source="jobillico"),
    offre(3, titre="Stagiaire en développement Web", lieu="Montréal (QC)", statut_stage="confirmed_stage",
          est_stage=True, competences=["JavaScript"], date_publication="2026-12-01"),
    offre(4, titre="Mécanicien d'autobus", pertinente_ti=False, date_publication="2026-12-06", source="jobillico"),
    offre(5, titre="Analyste", description="Vous utiliserez Python au quotidien", date_publication="2023-10-25",
          competences=["Python"], source="remotive", lieu="Télétravail (Canada)", modalite="Télétravail"),
    offre(6, titre="Programmeur", statut_stage="possible_stage"),
]


def ids(resultat):
    return [o["id"] for o in resultat]


class TestFiltrer(unittest.TestCase):
    def filtrer(self, favoris=None, **choix):
        return ids(filtrer(OFFRES, Filtres(**choix), favoris, AUJOURD_HUI))

    def test_par_defaut_offres_ti_plus_recentes_d_abord(self):
        self.assertEqual(self.filtrer(), ["x-1", "x-3", "x-2", "x-5", "x-6"])     # x-4 hors TI masquée

    def test_inclure_hors_ti(self):
        self.assertIn("x-4", self.filtrer(inclure_hors_ti=True))

    def test_mots_sans_accents_ni_majuscules(self):
        self.assertEqual(self.filtrer(mots="DEVELOPPEUR"), ["x-1"])
        self.assertEqual(self.filtrer(mots="développement web"), ["x-3"])     # tous les mots requis

    def test_mots_dans_description_et_competences(self):
        self.assertEqual(self.filtrer(mots="windows"), ["x-2"])
        self.assertEqual(self.filtrer(mots="python"), ["x-1", "x-5"])

    def test_tri_par_pertinence(self):
        # « python » dans le titre (x-1) passe avant « python » seulement dans la description (x-5)
        self.assertEqual(self.filtrer(mots="python", tri=TRI_PERTINENCE), ["x-1", "x-5"])

    def test_source_lieu_modalite(self):
        self.assertEqual(self.filtrer(sources=["jobillico"]), ["x-2"])
        self.assertEqual(self.filtrer(lieu="quebec"), ["x-1"])
        self.assertEqual(self.filtrer(modalites=["Télétravail"]), ["x-5"])

    def test_stages_et_emplois(self):
        self.assertEqual(self.filtrer(type_offre=STAGES), ["x-3", "x-6"])        # confirmé et possible
        self.assertEqual(self.filtrer(type_offre=EMPLOIS), ["x-1", "x-2", "x-5"])

    def test_competences_toutes_requises(self):
        self.assertEqual(self.filtrer(competences=["Python"]), ["x-1", "x-5"])
        self.assertEqual(self.filtrer(competences=["Python", "SQL"]), ["x-1"])

    def test_date(self):
        self.assertEqual(self.filtrer(publiees_depuis=7), ["x-1", "x-3"])          # date inconnue exclue
        self.assertEqual(self.filtrer(masquer_anciennes=True), ["x-1", "x-3", "x-2", "x-6"])   # date inconnue gardée

    def test_favoris(self):
        self.assertEqual(self.filtrer(favoris={"x-2", "x-4"}, favoris_seulement=True), ["x-2"])


class TestAffichage(unittest.TestCase):
    def test_choix_possibles(self):
        choix = choix_possibles(OFFRES)
        self.assertEqual(choix["sources"], ["jobboom", "jobillico", "remotive"])
        self.assertEqual(choix["modalites"], ["Hybride", "Télétravail"])
        self.assertEqual(choix["competences"][0], "Python")                        # la plus fréquente

    def test_anciennete_texte(self):
        for date_pub, attendu in [("2026-12-07", "aujourd'hui"), ("2026-12-06", "hier"), ("2026-12-02", "il y a 5 jours"),
                                  ("2026-09-01", "il y a 3 mois"), ("2023-10-25", "il y a 3 ans"), (None, "date inconnue")]:
            with self.subTest(date_pub=date_pub):
                self.assertEqual(anciennete_texte(date_pub, AUJOURD_HUI), attendu)

    def test_statistiques(self):
        self.assertEqual(statistiques(OFFRES, AUJOURD_HUI),
                         {"total": 6, "ti": 5, "stages": 2, "recentes": 3, "anciennes": 1})


if __name__ == "__main__":
    unittest.main()

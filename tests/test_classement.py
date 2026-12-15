"""Tests hors ligne du score de correspondance et du classement."""

import unittest
from datetime import date

from assistant.classement import POINTS, classer, competences_a_developper, correspondance
from assistant.cv import Profil

AUJOURD_HUI = date(2026, 12, 7)
PROFIL = Profil(competences=["Python", "SQL", "Git", "Windows"], langues=["Français"],
                postes_vises=["développeur", "support"], lieux=["Québec", "Lévis"],
                accepte_teletravail=True, type_recherche="Emplois")


def offre(**champs):
    base = {"id": "x", "source": "jobboom", "titre": "Développeur Python", "url": "u", "lieu": "Québec (QC)",
            "modalite": None, "description": None, "competences": ["Python", "SQL", "Docker", "Azure"],
            "date_publication": "2026-12-01", "statut_stage": "not_indicated", "est_stage": None,
            "pertinente_ti": True}
    base.update(champs)
    return base


class TestCorrespondance(unittest.TestCase):
    def test_points_par_critere(self):
        c = correspondance(offre(), PROFIL, AUJOURD_HUI)
        self.assertEqual(c.points, {"competences": 25, "poste": 20, "type": 10, "lieu": 10, "recence": 10})
        self.assertEqual(c.score, 75)
        self.assertEqual(c.communes, ["Python", "SQL"])
        self.assertEqual(c.manquantes, ["Docker", "Azure"])
        self.assertTrue(c.fiable)
        self.assertTrue(any("2 sur 4" in r for r in c.raisons))

    def test_critere_inconnu_vaut_la_moitie(self):
        c = correspondance(offre(titre="Développeur logiciel", competences=[], lieu=None, date_publication=None),
                           PROFIL, AUJOURD_HUI)
        self.assertEqual(c.points, {"competences": None, "poste": 20, "type": 10, "lieu": None, "recence": None})
        self.assertEqual(c.score, round(100 * (25 + 20 + 10 + 5 + 5) / 100))     # 65, pas 100
        self.assertFalse(c.fiable)

    def test_critere_sans_objet_retire(self):
        profil = Profil(competences=["Python", "SQL", "Git"], accepte_teletravail=False)   # ni poste, ni lieu, ni type
        c = correspondance(offre(competences=["Python", "SQL", "Git"]), profil, AUJOURD_HUI)
        self.assertEqual(set(c.points), {"competences", "recence"})
        self.assertEqual(c.score, 100)

    def test_competence_ajoutee_a_la_main_trouvee_dans_le_texte(self):
        profil = Profil(competences=["Python", "SQL", "Salesforce"])
        c = correspondance(offre(competences=["Python", "SQL"], description="Intégration avec Salesforce."), profil,
                           AUJOURD_HUI)
        self.assertEqual(c.communes, ["Python", "SQL", "Salesforce"])
        self.assertEqual(c.points["competences"], POINTS["competences"])

    def test_une_seule_competence_ne_suffit_pas(self):
        """Validation du 2026-12-15 : « Remote Office Assistant » avec seulement Excel obtenait 50 / 50."""
        c = correspondance(offre(competences=["Excel"]), Profil(competences=["Excel"]), AUJOURD_HUI)
        self.assertEqual(c.points["competences"], 17)                         # 1 sur 3, pas 1 sur 1
        self.assertIn("calcul sur 3", c.raisons[0])

    def test_type_stage_ou_emploi(self):
        stage = offre(titre="Stagiaire développeur", statut_stage="confirmed_stage")
        self.assertEqual(correspondance(stage, PROFIL, AUJOURD_HUI).points["type"], 0)
        profil_stage = Profil(competences=["Python"], type_recherche="Stages")
        self.assertEqual(correspondance(stage, profil_stage, AUJOURD_HUI).points["type"], 10)

    def test_lieu_et_teletravail(self):
        self.assertEqual(correspondance(offre(lieu="Montréal (QC)"), PROFIL, AUJOURD_HUI).points["lieu"], 0)
        self.assertEqual(correspondance(offre(lieu="Télétravail (Canada)"), PROFIL, AUJOURD_HUI).points["lieu"], 10)
        sans_tele = Profil(competences=["Python"], lieux=["Québec"], accepte_teletravail=False)
        self.assertEqual(correspondance(offre(lieu="Télétravail (Canada)"), sans_tele, AUJOURD_HUI).points["lieu"], 0)

    def test_recence(self):
        self.assertEqual(correspondance(offre(date_publication="2026-10-20"), PROFIL, AUJOURD_HUI).points["recence"], 5)
        self.assertEqual(correspondance(offre(date_publication="2023-10-25"), PROFIL, AUJOURD_HUI).points["recence"], 0)

    def test_alertes_sans_points(self):
        c = correspondance(offre(titre="Développeur sénior", description="Poste bilingue"), PROFIL, AUJOURD_HUI)
        self.assertEqual(len(c.alertes), 2)                                       # anglais + niveau avancé
        avec_anglais = Profil(competences=["Python"], langues=["Français", "Anglais"])
        self.assertEqual(correspondance(offre(description="bilingue"), avec_anglais, AUJOURD_HUI).alertes, [])

    def test_mot_entier_seulement(self):
        profil = Profil(competences=["C"], postes_vises=["TI"])
        c = correspondance(offre(competences=[], titre="Gestionnaire de compte", description="Contact client"),
                           profil, AUJOURD_HUI)
        self.assertEqual(c.points["poste"], 0)                    # « ti » n'est pas trouvé dans « gestionnaire »
        self.assertEqual(c.communes, [])                          # « C » n'est pas trouvé dans « Contact »


class TestClasser(unittest.TestCase):
    def test_ordre_et_hors_ti_exclues(self):
        offres = [offre(id="moyenne"), offre(id="parfaite", competences=["Python", "SQL"]),
                  offre(id="hors-ti", pertinente_ti=False, competences=["Python", "SQL"]),
                  offre(id="inconnue", titre="Développeur logiciel", competences=[], date_publication=None)]
        classement = classer(offres, PROFIL, AUJOURD_HUI)
        self.assertEqual([o["id"] for o, _ in classement], ["parfaite", "moyenne", "inconnue"])

    def test_a_score_egal_l_offre_fiable_d_abord(self):
        fiable = offre(id="fiable", competences=["Python", "SQL", "Azure", "Docker"], date_publication="2026-12-01")
        vague = offre(id="vague", titre="Développeur logiciel", competences=[], date_publication="2026-12-06")
        self.assertEqual(correspondance(fiable, PROFIL, AUJOURD_HUI).score,
                         correspondance(vague, PROFIL, AUJOURD_HUI).score)
        self.assertEqual([o["id"] for o, _ in classer([vague, fiable], PROFIL, AUJOURD_HUI)], ["fiable", "vague"])

    def test_competences_a_developper(self):
        offres = [offre(id=str(i)) for i in range(3)] + [offre(id="3", competences=["Kubernetes"])]
        resultat = competences_a_developper(classer(offres, PROFIL, AUJOURD_HUI))
        self.assertEqual(resultat[:2], [("Docker", 3), ("Azure", 3)])


if __name__ == "__main__":
    unittest.main()

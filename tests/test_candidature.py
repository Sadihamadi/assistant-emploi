"""Tests hors ligne de l'aide à la candidature (CV d'exemple fictif, aucune donnée réelle)."""

import io
import unittest
from datetime import date
from pathlib import Path

from assistant.candidature import (Identite, analyser, conseils_cv, conseils_en_texte, de, en_docx, lettre,
                                   lignes_du_cv, preuves_dans_cv, verifier)
from assistant.cv import analyser_cv

AUJOURD_HUI = date(2026, 12, 7)
TEXTE_CV = (Path(__file__).resolve().parents[1] / "docs" / "exemples" / "cv_exemple.txt").read_text(encoding="utf-8")
PROFIL = analyser_cv(TEXTE_CV)
PROFIL.postes_vises, PROFIL.lieux = ["informatique", "développeur"], ["Québec"]
IDENTITE = Identite(nom="Camille Exemple", courriel="camille@exemple.ca", ville="Québec", feminin=True)


def offre(**champs):
    base = {"id": "tc-1", "source": "talent", "titre": "Analyste en informatique", "url": "u",
            "entreprise": "Organisme Exemple", "lieu": "Québec (QC)", "modalite": None,
            "description": "Python, SQL et Azure. Poste bilingue.", "competences": ["Azure", "Python", "SQL"],
            "date_publication": "2026-12-01", "statut_stage": "not_indicated", "est_stage": None,
            "pertinente_ti": True}
    base.update(champs)
    return base


class TestFrancais(unittest.TestCase):
    def test_elision(self):
        self.assertEqual(de("analyste"), "d'")
        self.assertEqual(de("intégrateur"), "d'")
        self.assertEqual(de("technicien"), "de ")

    def test_phrase_coupee_par_la_mise_en_page(self):
        lignes = lignes_du_cv("PROJETS\nAssistant : collecte en Python, base SQLite,\ninterface Streamlit.\nAutre ligne.")
        self.assertEqual(lignes, ["PROJETS", "Assistant : collecte en Python, base SQLite, interface Streamlit.",
                                  "Autre ligne."])


class TestAnalyse(unittest.TestCase):
    def test_preuves_hors_des_listes(self):
        preuves = preuves_dans_cv(TEXTE_CV, ["Python", "Windows", "Jira"])
        self.assertIn("Python", preuves)                   # projet « Assistant de recherche d'emploi »
        self.assertIn("Windows", preuves)                  # emploi étudiant en soutien technique
        self.assertNotIn("Jira", preuves)                  # seulement dans « Outils : … »

    def test_points_forts_et_a_ameliorer(self):
        a = analyser(offre(), PROFIL, TEXTE_CV, AUJOURD_HUI)
        self.assertIn("Python : demandé par l'offre et présent dans votre CV (avec un exemple concret)", a.points_forts)
        self.assertIn("Azure : demandé par l'offre, absent de votre CV", a.a_ameliorer)
        self.assertTrue(any("SQL : seulement listé" in p for p in a.a_ameliorer))

    def test_offre_sans_description(self):
        a = analyser(offre(description=None, competences=[]), PROFIL, TEXTE_CV, AUJOURD_HUI)
        self.assertTrue(any("lisez l'offre originale" in p for p in a.a_ameliorer))

    def test_conseils(self):
        a = analyser(offre(), PROFIL, TEXTE_CV, AUJOURD_HUI)
        conseils = {c.titre: c.detail for c in conseils_cv(offre(), PROFIL, TEXTE_CV, IDENTITE, a)}
        self.assertEqual(conseils["Phrase d'accroche (en haut du CV)"],
                         "Étudiante en informatique à la recherche d'un poste d'analyste en informatique. "
                         "Compétences clés pour ce poste : Python, SQL.")
        self.assertIn("Ne l'ajoutez pas", conseils["Compétence demandée : Azure"].replace("Sinon, ne", "Ne"))
        self.assertNotIn("Azure", conseils["Phrase d'accroche (en haut du CV)"])   # jamais présentée comme acquise
        stage = offre(titre="Stagiaire en développement", statut_stage="confirmed_stage")
        self.assertIn("Stage", [c.titre for c in conseils_cv(stage, PROFIL, TEXTE_CV, IDENTITE,
                                                             analyser(stage, PROFIL, TEXTE_CV, AUJOURD_HUI))])


class TestLettre(unittest.TestCase):
    def setUp(self):
        self.lettre = lettre(offre(), PROFIL, TEXTE_CV, IDENTITE, AUJOURD_HUI)

    def test_structure(self):
        for morceau in ["Camille Exemple\nQuébec\ncamille@exemple.ca", "Québec, le 7 décembre 2026",
                        "Objet : candidature au poste d'analyste en informatique", "Madame, Monsieur,",
                        "chez Organisme Exemple, offre publiée sur Talent.com.", "salutations distinguées"]:
            self.assertIn(morceau, self.lettre)
        self.assertTrue(self.lettre.endswith("Camille Exemple"))

    def test_competences_du_cv_et_manquantes_a_apprendre(self):
        self.assertIn("Votre offre demande notamment Python et SQL.", self.lettre)
        self.assertIn("Je n'ai pas encore travaillé avec Azure, mais je suis prête à me former rapidement.", self.lettre)
        self.assertIn("« Assistant de recherche d'emploi (projet de session)", self.lettre)   # exemple tiré du CV

    def test_accords(self):
        masculin = lettre(offre(), PROFIL, TEXTE_CV, Identite(nom="Sam"), AUJOURD_HUI)
        self.assertIn("Étudiant en informatique", masculin)
        self.assertIn("heureux de vous rencontrer", masculin)
        self.assertIn("Le 7 décembre 2026", masculin)                # sans ville : pas de lieu inventé

    def test_etudiant_seulement_si_le_cv_le_dit(self):
        """Validation du 2026-12-15 : une diplômée d'AEC était présentée comme « étudiante »."""
        diplomee = "AEC en soutien informatique (2025 - 2026). Technicienne en soutien, Windows et Active Directory."
        texte = lettre(offre(), analyser_cv(diplomee), diplomee, IDENTITE, AUJOURD_HUI)
        self.assertNotIn("Étudiante", texte)
        self.assertIn("Je vous présente ma candidature au poste d'analyste en informatique", texte)
        self.assertIn("Étudiante en informatique", self.lettre)                  # CV d'exemple : « Étudiante finissante »

    def test_stage_et_premier_du_mois(self):
        texte = lettre(offre(titre="Stagiaire développeur", statut_stage="confirmed_stage"), PROFIL, TEXTE_CV,
                       IDENTITE, date(2027, 1, 1))
        self.assertIn("1er janvier 2027", texte)
        self.assertIn("Ce stage serait pour moi l'occasion", texte)

    def test_la_lettre_par_regles_passe_le_controle(self):
        self.assertEqual(verifier(self.lettre, PROFIL, TEXTE_CV), [])


class TestVerifier(unittest.TestCase):
    def test_inventions_detectees(self):
        texte = "J'ai 5 ans d'expérience avec Kubernetes. Je suis titulaire d'un baccalauréat en génie logiciel."
        problemes = verifier(texte, PROFIL, TEXTE_CV)
        self.assertEqual(len(problemes), 3)
        self.assertTrue(problemes[0].startswith("Compétence absente de votre CV : Kubernetes"))
        self.assertIn("5 ans d'expérience", problemes[1])
        self.assertEqual(problemes[2], "Diplôme absent de votre CV : Baccalauréat")

    def test_competence_a_apprendre_permise(self):
        self.assertEqual(verifier("Je n'ai pas encore utilisé Kubernetes, mais j'ai hâte de l'apprendre.",
                                  PROFIL, TEXTE_CV), [])

    def test_competence_du_cv_permise(self):
        self.assertEqual(verifier("J'ai développé une application en Python avec Django.", PROFIL, TEXTE_CV), [])


class TestExport(unittest.TestCase):
    def test_docx_lisible(self):
        from docx import Document
        octets = en_docx("Ligne 1\nLigne 2\n\nParagraphe 2", titre="Lettre")
        texte = "\n".join(p.text for p in Document(io.BytesIO(octets)).paragraphs)
        self.assertIn("Lettre", texte)
        self.assertIn("Ligne 1\nLigne 2", texte)
        self.assertIn("Paragraphe 2", texte)

    def test_conseils_en_texte(self):
        a = analyser(offre(), PROFIL, TEXTE_CV, AUJOURD_HUI)
        texte = conseils_en_texte(offre(), a, conseils_cv(offre(), PROFIL, TEXTE_CV, IDENTITE, a))
        self.assertIn("Score de correspondance :", texte)
        self.assertIn("Points forts\n• Python", texte)


if __name__ == "__main__":
    unittest.main()

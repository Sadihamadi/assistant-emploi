"""Tests hors ligne de la lecture et de l'analyse du CV (fichiers créés pendant le test, aucun vrai CV)."""

import io
import unittest
from pathlib import Path

from assistant.cv import Profil, analyser_cv, lire_cv

CV_EXEMPLE = Path(__file__).resolve().parents[1] / "docs" / "exemples" / "cv_exemple.txt"


def texte_exemple() -> str:
    return CV_EXEMPLE.read_text(encoding="utf-8")


def docx_en_octets(paragraphes, tableau=None) -> bytes:
    from docx import Document
    document = Document()
    for texte in paragraphes:
        document.add_paragraph(texte)
    if tableau:
        table = document.add_table(rows=1, cols=len(tableau))
        for cellule, texte in zip(table.rows[0].cells, tableau):
            cellule.text = texte
    sortie = io.BytesIO()
    document.save(sortie)
    return sortie.getvalue()


def pdf_en_octets(lignes) -> bytes:
    from reportlab.pdfgen import canvas
    sortie = io.BytesIO()
    page = canvas.Canvas(sortie)
    for i, ligne in enumerate(lignes):
        page.drawString(72, 760 - 16 * i, ligne)
    page.save()
    return sortie.getvalue()


class TestLireCV(unittest.TestCase):
    def test_texte_utf8_et_bloc_notes(self):
        texte = texte_exemple()
        self.assertIn("CAMILLE EXEMPLE", lire_cv("cv.txt", texte.encode("utf-8")))
        self.assertIn("Québec", lire_cv("cv.txt", texte.encode("cp1252", errors="replace")))

    def test_word_avec_tableau(self):
        octets = docx_en_octets(["Camille Exemple, étudiante en informatique à Québec.",
                                 "Expérience en soutien technique et développement Web."],
                                tableau=["Compétences : Python, SQL", "Langues : français, anglais"])
        texte = lire_cv("cv.docx", octets)
        self.assertIn("soutien technique", texte)
        self.assertIn("Python, SQL", texte)                       # texte des tableaux lu aussi

    def test_pdf(self):
        try:
            octets = pdf_en_octets(["Camille Exemple - etudiante en informatique a Quebec",
                                    "Competences : Python, Django, Docker et Git", "Langues : francais, anglais"])
        except ImportError:
            self.skipTest("reportlab non installé (sert seulement à fabriquer le PDF du test)")
        self.assertIn("Django", lire_cv("CV.PDF", octets))

    def test_erreurs_claires(self):
        with self.assertRaisesRegex(ValueError, "format non pris en charge"):
            lire_cv("photo.png", b"...")
        with self.assertRaisesRegex(ValueError, "presque pas de texte"):
            lire_cv("cv.txt", b"Camille")
        with self.assertRaisesRegex(ValueError, "impossible de lire"):
            lire_cv("cv.docx", b"ceci n'est pas un fichier Word")


class TestAnalyserCV(unittest.TestCase):
    def test_cv_exemple(self):
        profil = analyser_cv(texte_exemple())
        for competence in ["Python", "Django", "React", "SQL", "Git", "Docker", "Windows", "Jira"]:
            self.assertIn(competence, profil.competences)
        self.assertEqual(profil.langues, ["Français", "Anglais"])
        self.assertEqual(profil.formations, ["DEC"])

    def test_pieges_des_diplomes(self):
        texte = "Maîtrise de Python. Scrum Master certifié. Emploi de juin à déc. 2025. Disponible en déc 2026."
        self.assertEqual(analyser_cv(texte).formations, [])
        texte = "Maîtrise en informatique (Université Laval). Baccalauréat en génie logiciel. AEC en réseautique."
        self.assertEqual(analyser_cv(texte).formations, ["AEC", "Baccalauréat", "Maîtrise"])

    def test_bilingue(self):
        self.assertEqual(analyser_cv("Je suis bilingue.").langues, ["Français", "Anglais"])

    def test_preferences_jamais_deduites(self):
        profil = analyser_cv(texte_exemple())                     # le CV dit « à la recherche d'un stage »
        self.assertEqual((profil.postes_vises, profil.lieux, profil.type_recherche), ([], [], "Tous"))

    def test_aller_retour_dictionnaire(self):
        profil = Profil(competences=["Python"], lieux=["Québec"], type_recherche="Stages")
        self.assertEqual(Profil.depuis_dict(profil.en_dict()), profil)
        self.assertEqual(Profil.depuis_dict({"competences": ["SQL"], "champ_inconnu": 1}).competences, ["SQL"])


if __name__ == "__main__":
    unittest.main()

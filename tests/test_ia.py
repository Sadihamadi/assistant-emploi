"""Tests hors ligne de l'IA facultative : faux client, aucun appel réseau, aucune vraie clé."""

import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from assistant import ia
from assistant.cv import Profil

OFFRE = {"id": "x", "titre": "Analyste", "url": "u", "entreprise": None, "lieu": "Québec (QC)",
         "description": "Python " * 5000}


class FauxClient:
    def __init__(self, texte="Madame, Monsieur,\n\nLettre réécrite.", erreur=None):
        self.texte, self.erreur, self.appels = texte, erreur, []
        self.messages = self

    def create(self, **arguments):
        self.appels.append(arguments)
        if self.erreur:
            raise self.erreur
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=self.texte)])


class TestConfiguration(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.addCleanup(self.dossier.cleanup)
        self.env = Path(self.dossier.name) / ".env"
        patch = mock.patch.dict(os.environ, {}, clear=True)
        patch.start()
        self.addCleanup(patch.stop)

    def test_sans_fichier_env(self):
        self.assertEqual(ia.configuration(self.env), (None, ia.MODELE_PAR_DEFAUT))
        self.assertFalse(ia.disponible(self.env))

    def test_fichier_env(self):
        self.env.write_text('# commentaire\nANTHROPIC_API_KEY="cle-de-test"\nANTHROPIC_MODEL=\n', encoding="utf-8")
        self.assertEqual(ia.configuration(self.env), ("cle-de-test", ia.MODELE_PAR_DEFAUT))
        self.assertTrue(ia.disponible(self.env))

    def test_cle_vide_comme_dans_env_example(self):
        self.env.write_text("ANTHROPIC_API_KEY=\n", encoding="utf-8")
        self.assertFalse(ia.disponible(self.env))

    def test_sans_cle_message_clair(self):
        with self.assertRaisesRegex(ia.IAIndisponible, "aucune clé"):
            ia.rediger_lettre(OFFRE, Profil(), "cv", "lettre", chemin_env=self.env)


class TestRediger(unittest.TestCase):
    def test_envoi_et_reponse(self):
        client = FauxClient()
        texte = ia.rediger_lettre(OFFRE, Profil(competences=["Python"]), "Mon CV", "Lettre de départ", client=client)
        self.assertEqual(texte, "Madame, Monsieur,\n\nLettre réécrite.")
        (appel,) = client.appels
        self.assertIn("N'invente aucune compétence", appel["system"])
        contenu = appel["messages"][0]["content"]
        self.assertIn("Mon CV", contenu)
        self.assertIn("Lettre de départ", contenu)
        self.assertLess(contenu.count("Python"), 1000)                   # description tronquée

    def test_erreur_du_service(self):
        with self.assertRaisesRegex(ia.IAIndisponible, "n'a pas répondu"):
            ia.rediger_lettre(OFFRE, Profil(), "cv", "lettre", client=FauxClient(erreur=TimeoutError()))

    def test_reponse_vide(self):
        with self.assertRaisesRegex(ia.IAIndisponible, "vide"):
            ia.rediger_lettre(OFFRE, Profil(), "cv", "lettre", client=FauxClient(texte="  "))


if __name__ == "__main__":
    unittest.main()

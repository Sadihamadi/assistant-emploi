"""Test de fumée de l'interface : app.py s'exécute de bout en bout avec un faux Streamlit.

Streamlit n'est pas nécessaire pour ce test. Le faux module répond comme un utilisateur qui n'a encore
rien touché (champs vides, premier choix des listes, aucun bouton cliqué). Le test vérifie que le
script ne plante pas, construit la base depuis donnees/brut/ et affiche bien les offres.
"""

import importlib
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock

import collecter
from assistant import stockage
from assistant.modele import Offre, exporter_json


def faux_streamlit() -> mock.MagicMock:
    """Chaque fonction de Streamlit est remplacée ; quelques-unes renvoient une valeur « par défaut ».
    Les textes affichés (markdown, subheader) sont gardés dans ``faux.affiche``."""
    faux = mock.MagicMock()
    faux.affiche = []
    defaut = {"text_input": "", "multiselect": [], "checkbox": False, "button": False,
              "download_button": False, "number_input": 1, "file_uploader": None, "form_submit_button": False}
    for cible in (faux, faux.sidebar):
        for nom, valeur in defaut.items():
            getattr(cible, nom).return_value = valeur
        cible.radio.side_effect = lambda libelle, options, *a, **k: options[0]
        cible.selectbox.side_effect = lambda libelle, options, *a, **k: options[0]
        cible.slider.side_effect = lambda libelle, mini, maxi, valeur=None, *a, **k: valeur
    faux.columns.side_effect = lambda n, *a, **k: [mock.MagicMock() for _ in range(n if isinstance(n, int) else len(n))]
    faux.tabs.side_effect = lambda noms: [mock.MagicMock() for _ in noms]
    faux.markdown.side_effect = lambda texte, *a, **k: faux.affiche.append(texte)
    faux.subheader.side_effect = lambda texte, *a, **k: faux.affiche.append(texte)
    faux.progress.side_effect = lambda valeur, text="", **k: faux.affiche.append(text)
    faux.session_state = {}
    return faux


class TestApp(unittest.TestCase):
    def lancer_app(self, dossier: str, avant=None) -> mock.MagicMock:
        """Exécute app.py avec un faux Streamlit ; ``avant(base)`` prépare la base (ex. un profil)."""
        brut = Path(dossier) / "brut"
        base = Path(dossier) / "offres.db"
        faux = faux_streamlit()
        originale = collecter.main

        def main_isole(arguments):
            return originale(list(arguments) + ["--dossier", str(brut), "--base", str(base),
                                                "--export", str(Path(dossier) / "offres.json")])

        with mock.patch.dict(sys.modules, {"streamlit": faux}), \
             mock.patch.object(stockage, "BASE_PAR_DEFAUT", base), \
             mock.patch.object(collecter, "DOSSIER_BRUT", brut), \
             mock.patch.object(collecter, "main", main_isole), redirect_stdout(StringIO()):
            if avant:
                main_isole(["--depuis-brut"])
                connexion = stockage.connecter(base)
                avant(connexion)
                connexion.close()
            sys.modules.pop("app", None)
            importlib.import_module("app")
            sys.modules.pop("app", None)
        return faux

    def test_classement_avec_un_profil(self):
        with tempfile.TemporaryDirectory() as dossier:
            exporter_json([Offre(id="jb-1", source="jobboom", titre="Développeur Python", url="https://x/1",
                                 description="Python et Docker", date_publication="2026-12-01")],
                          Path(dossier) / "brut" / "offres_jobboom.json")
            faux = self.lancer_app(dossier, lambda base: stockage.enregistrer_profil(
                base, {"competences": ["Python"], "postes_vises": ["développeur"]}, "texte", "cv.txt"))
        scores = [t for t in faux.affiche if isinstance(t, str) and t.startswith("Score :")]
        self.assertEqual(len(scores), 1)
        self.assertIn("À développer : `Docker`", faux.affiche)

    def test_app_s_execute_et_affiche_les_offres(self):
        with tempfile.TemporaryDirectory() as dossier:
            brut = Path(dossier) / "brut"
            exporter_json([Offre(id="jb-1", source="jobboom", titre="Développeur Python", url="https://x/1",
                                 date_publication="2026-12-01"),
                           Offre(id="jb-2", source="jobboom", titre="Mécanicien", url="https://x/2")],
                          brut / "offres_jobboom.json")
            base = Path(dossier) / "offres.db"
            faux = faux_streamlit()
            originale = collecter.main

            def main_isole(arguments):                     # la collecte écrit dans le dossier temporaire
                return originale(list(arguments) + ["--dossier", str(brut), "--base", str(base),
                                                    "--export", str(Path(dossier) / "offres.json")])

            with mock.patch.dict(sys.modules, {"streamlit": faux}), \
                 mock.patch.object(stockage, "BASE_PAR_DEFAUT", base), \
                 mock.patch.object(collecter, "DOSSIER_BRUT", brut), \
                 mock.patch.object(collecter, "main", main_isole), redirect_stdout(StringIO()):
                sys.modules.pop("app", None)
                importlib.import_module("app")
                sys.modules.pop("app", None)

            self.assertTrue(base.exists())                                     # base construite au 1er lancement
            self.assertIn("1 offre", faux.affiche)                             # « Mécanicien » masqué (hors TI)
            self.assertIn("**Développeur Python**", faux.affiche)
            self.assertTrue(json.loads((Path(dossier) / "offres.json").read_text(encoding="utf-8"))["nombre"] == 2)


if __name__ == "__main__":
    unittest.main()

"""Tests hors ligne de la base SQLite (base en mémoire, aucun fichier)."""

import json
import tempfile
import unittest
from pathlib import Path

from assistant import stockage
from assistant.modele import Offre

J1, J2, J3 = "2026-12-01T12:00:00+00:00", "2026-12-02T12:00:00+00:00", "2026-12-03T12:00:00+00:00"


def offre(i, source="jobboom", **champs):
    return Offre(id=f"jb-{i}", source=source, titre=champs.pop("titre", f"Poste {i}"),
                 url=f"https://www.jobboom.com/p{i}", **champs)


class TestStockage(unittest.TestCase):
    def setUp(self):
        self.base = stockage.connecter(":memory:")

    def tearDown(self):
        self.base.close()

    def test_aller_retour_sans_perte(self):
        o = offre(1, entreprise="ACME", est_stage=True, competences=["Python", "SQL"], doublons=["ge-9"],
                  statut_stage="confirmed_stage", pertinente_ti=True, latitude=46.8)
        stockage.enregistrer(self.base, [o], {"jobboom"}, J1)
        (lu,) = stockage.lister(self.base)
        self.assertEqual(lu["competences"], ["Python", "SQL"])
        self.assertEqual(lu["doublons"], ["ge-9"])
        self.assertIs(lu["est_stage"], True)
        self.assertIs(lu["pertinente_ti"], True)
        self.assertIsNone(lu["province"])                       # rien d'inventé à l'enregistrement
        self.assertEqual((lu["premiere_vue"], lu["derniere_vue"], lu["active"]), (J1, J1, True))

    def test_nouvelles_connues_disparues(self):
        stockage.enregistrer(self.base, [offre(1), offre(2)], {"jobboom"}, J1)
        bilan = stockage.enregistrer(self.base, [offre(2), offre(3)], {"jobboom"}, J2)
        self.assertEqual((bilan.nouvelles, bilan.mises_a_jour, bilan.disparues), (1, 1, 1))
        self.assertEqual([o["id"] for o in stockage.lister(self.base)], ["jb-2", "jb-3"])
        self.assertEqual(len(stockage.lister(self.base, actives_seulement=False)), 3)

    def test_source_en_panne_ses_offres_ne_disparaissent_pas(self):
        stockage.enregistrer(self.base, [offre(1), offre(5, source="jobillico")], {"jobboom", "jobillico"}, J1)
        bilan = stockage.enregistrer(self.base, [offre(1)], {"jobboom"}, J2)       # Jobillico n'a pas répondu
        self.assertEqual(bilan.disparues, 0)
        self.assertEqual(len(stockage.lister(self.base)), 2)

    def test_offre_revenue(self):
        stockage.enregistrer(self.base, [offre(1)], {"jobboom"}, J1)
        stockage.enregistrer(self.base, [], {"jobboom"}, J2)
        bilan = stockage.enregistrer(self.base, [offre(1)], {"jobboom"}, J3)
        self.assertEqual(bilan.reactivees, 1)
        (lu,) = stockage.lister(self.base)
        self.assertEqual((lu["premiere_vue"], lu["derniere_vue"]), (J1, J3))

    def test_une_information_connue_n_est_pas_effacee(self):
        complete = offre(1, entreprise="ACME", description="Python et SQL", competences=["Python", "SQL"],
                         statut_stage="possible_stage")
        stockage.enregistrer(self.base, [complete], {"jobboom"}, J1)
        sans_fiche = offre(1, titre="Poste 1 (titre mis à jour)", statut_stage="not_indicated")
        stockage.enregistrer(self.base, [sans_fiche], {"jobboom"}, J2)
        (lu,) = stockage.lister(self.base)
        self.assertEqual(lu["titre"], "Poste 1 (titre mis à jour)")
        self.assertEqual((lu["entreprise"], lu["description"]), ("ACME", "Python et SQL"))
        self.assertEqual(lu["competences"], ["Python", "SQL"])
        self.assertEqual(lu["statut_stage"], "possible_stage")

    def test_doublon_fusionne_plus_tard_n_a_plus_sa_ligne(self):
        stockage.enregistrer(self.base, [offre(1), offre(2)], {"jobboom"}, J1)
        stockage.enregistrer(self.base, [offre(1, doublons=["jb-2"])], {"jobboom"}, J2)
        self.assertEqual([o["id"] for o in stockage.lister(self.base, actives_seulement=False)], ["jb-1"])

    def test_ordre_plus_recentes_d_abord(self):
        stockage.enregistrer(self.base, [offre(1, date_publication="2026-11-01"), offre(2),
                                         offre(3, date_publication="2026-11-30")], {"jobboom"}, J1)
        self.assertEqual([o["id"] for o in stockage.lister(self.base)], ["jb-3", "jb-1", "jb-2"])

    def test_historique_des_collectes(self):
        stockage.enregistrer(self.base, [offre(1)], {"jobboom"}, J1, rapport={"total": 1})
        derniere = stockage.derniere_collecte(self.base)
        self.assertEqual((derniere["date"], derniere["sources_ok"], derniere["nouvelles"]), (J1, ["jobboom"], 1))
        self.assertEqual(derniere["rapport"], {"total": 1})

    def test_historique(self):
        stockage.enregistrer(self.base, [offre(1)], {"jobboom"}, J1)
        stockage.enregistrer(self.base, [offre(2)], {"jobboom"}, J2)
        lignes = stockage.historique(self.base)
        self.assertEqual([(l["date"], l["nouvelles"], l["disparues"]) for l in lignes], [(J2, 1, 1), (J1, 1, 0)])
        self.assertEqual(lignes[0]["sources_ok"], ["jobboom"])

    def test_transaction_annulee_en_cas_d_erreur(self):
        stockage.enregistrer(self.base, [offre(1)], {"jobboom"}, J1)
        with self.assertRaises(Exception):
            stockage.enregistrer(self.base, [offre(2), Offre(id="x", source="jobboom", titre=None, url="u")],
                                 {"jobboom"}, J2)
        self.assertEqual([o["id"] for o in stockage.lister(self.base)], ["jb-1"])   # jb-2 non ajoutée

    def test_favoris(self):
        stockage.enregistrer(self.base, [offre(1), offre(2)], {"jobboom"}, J1)
        stockage.ajouter_favori(self.base, "jb-1", "  Postuler avant vendredi ")
        stockage.ajouter_favori(self.base, "jb-2")
        stockage.ajouter_favori(self.base, "jb-2", "relancer")                   # mise à jour de la note
        self.assertEqual(stockage.favoris(self.base), {"jb-1": "Postuler avant vendredi", "jb-2": "relancer"})
        stockage.retirer_favori(self.base, "jb-1")
        self.assertEqual(list(stockage.favoris(self.base)), ["jb-2"])
        with self.assertRaises(KeyError):
            stockage.ajouter_favori(self.base, "inconnue")

    def test_favori_d_une_offre_devenue_doublon(self):
        stockage.enregistrer(self.base, [offre(1), offre(2)], {"jobboom"}, J1)
        stockage.ajouter_favori(self.base, "jb-2", "ma note")
        stockage.enregistrer(self.base, [offre(1, doublons=["jb-2"])], {"jobboom"}, J2)
        self.assertEqual(stockage.favoris(self.base), {"jb-1": "ma note"})       # favori reporté, pas perdu

    def test_profil(self):
        self.assertIsNone(stockage.lire_profil(self.base))
        stockage.enregistrer_profil(self.base, {"competences": ["Python"]}, "texte du CV", "cv.pdf")
        stockage.enregistrer_profil(self.base, {"competences": ["Python", "SQL"]})       # sans nouveau CV
        lu = stockage.lire_profil(self.base)
        self.assertEqual(lu["profil"], {"competences": ["Python", "SQL"]})
        self.assertEqual((lu["texte_cv"], lu["nom_fichier"]), ("texte du CV", "cv.pdf"))  # CV gardé
        stockage.effacer_profil(self.base)
        self.assertIsNone(stockage.lire_profil(self.base))

    def test_export_json(self):
        stockage.enregistrer(self.base, [offre(1), offre(2, source="remotive")], {"jobboom", "remotive"}, J1)
        with tempfile.TemporaryDirectory() as dossier:
            chemin = stockage.exporter_json(self.base, Path(dossier) / "offres.json")
            document = json.loads(chemin.read_text(encoding="utf-8"))
        self.assertEqual((document["nombre"], document["par_source"]), (2, {"jobboom": 1, "remotive": 1}))


if __name__ == "__main__":
    unittest.main()

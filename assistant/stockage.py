"""Base SQLite des offres : enregistrement d'une collecte, historique et lecture.

Pourquoi SQLite : une seule base dans un fichier (``donnees/offres.db``), incluse dans Python (``sqlite3``),
avec des requêtes pour filtrer et mettre à jour sans réécrire tout le jeu de données.

Historique (idée reprise de Kandet et de Mamadou : offres nouvelles et disparues) :
- ``premiere_vue`` / ``derniere_vue`` : dates de la première et de la dernière collecte qui ont vu l'offre ;
- ``active`` passe à 0 quand une offre n'est plus vue, **seulement si sa source a répondu** à cette collecte.
  Si un site était en panne, on ne sait pas si ses offres ont disparu : elles restent actives.

Rien n'est perdu à la mise à jour : si une collecte n'a pas rouvert la fiche d'une offre, la description
(et les autres champs) déjà enregistrés sont gardés (``COALESCE(nouvelle valeur, ancienne valeur)``).
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, fields
from datetime import datetime, timezone
from pathlib import Path

from assistant.modele import Offre

RACINE = Path(__file__).resolve().parents[1]
BASE_PAR_DEFAUT = RACINE / "donnees" / "offres.db"

COLONNES = [f.name for f in fields(Offre)]
COLONNES_LISTES = ("competences", "doublons")
COLONNES_BOOLEENNES = ("est_stage", "pertinente_ti")

SCHEMA = """
CREATE TABLE IF NOT EXISTS offres (
    id                TEXT PRIMARY KEY,
    source            TEXT NOT NULL,
    titre             TEXT NOT NULL,
    url               TEXT NOT NULL,
    source_partenaire TEXT,
    entreprise        TEXT,
    lieu              TEXT,
    province          TEXT,
    latitude          REAL,
    longitude         REAL,
    date_publication  TEXT,
    type_poste        TEXT,
    modalite          TEXT,
    est_stage         INTEGER,
    salaire           TEXT,
    description       TEXT,
    competences       TEXT NOT NULL DEFAULT '[]',
    doublons          TEXT NOT NULL DEFAULT '[]',
    statut_stage      TEXT,
    pertinente_ti     INTEGER,
    premiere_vue      TEXT NOT NULL,
    derniere_vue      TEXT NOT NULL,
    active            INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX IF NOT EXISTS idx_offres_active ON offres(active, date_publication);

CREATE TABLE IF NOT EXISTS collectes (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    date          TEXT NOT NULL,
    sources_ok    TEXT NOT NULL,
    recues        INTEGER NOT NULL,
    nouvelles     INTEGER NOT NULL,
    mises_a_jour  INTEGER NOT NULL,
    reactivees    INTEGER NOT NULL,
    disparues     INTEGER NOT NULL,
    rapport       TEXT
);

-- Profil du candidat (une seule ligne) : jamais publié, la base est exclue du dépôt.
CREATE TABLE IF NOT EXISTS profil (
    id          INTEGER PRIMARY KEY CHECK (id = 1),
    profil      TEXT NOT NULL,
    texte_cv    TEXT,
    nom_fichier TEXT,
    modifie_le  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS favoris (
    offre_id  TEXT PRIMARY KEY REFERENCES offres(id),
    ajoute_le TEXT NOT NULL,
    note      TEXT
);
"""


@dataclass
class BilanCollecte:
    recues: int = 0
    nouvelles: int = 0
    mises_a_jour: int = 0
    reactivees: int = 0
    disparues: int = 0

    def __str__(self) -> str:
        return (f"{self.recues} offres enregistrées : {self.nouvelles} nouvelles, {self.mises_a_jour} déjà connues "
                f"(dont {self.reactivees} revenues), {self.disparues} disparues")


def maintenant() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connecter(chemin: str | Path = BASE_PAR_DEFAUT) -> sqlite3.Connection:
    """Ouvre (et crée au besoin) la base. ``":memory:"`` donne une base temporaire, pour les tests."""
    if str(chemin) != ":memory:":
        Path(chemin).parent.mkdir(parents=True, exist_ok=True)
    connexion = sqlite3.connect(chemin)
    connexion.row_factory = sqlite3.Row
    connexion.executescript(SCHEMA)
    return connexion


def _valeur_sql(nom: str, valeur):
    if nom in COLONNES_LISTES:
        return json.dumps(valeur or [], ensure_ascii=False)
    if nom in COLONNES_BOOLEENNES and valeur is not None:
        return int(valeur)
    return valeur


def _affectation(colonne: str) -> str:
    """Morceau de « UPDATE … SET » : une valeur absente (None, liste vide, stage « non indiqué »)
    ne remplace jamais une valeur déjà connue."""
    if colonne in ("source", "titre", "url"):
        return f"{colonne} = ?"
    if colonne in COLONNES_LISTES:
        return f"{colonne} = COALESCE(NULLIF(?, '[]'), {colonne})"
    if colonne == "statut_stage":
        return f"{colonne} = COALESCE(NULLIF(?, 'not_indicated'), {colonne})"
    return f"{colonne} = COALESCE(?, {colonne})"


def enregistrer(connexion: sqlite3.Connection, offres: list[Offre], sources_ok: set[str],
                date: str | None = None, rapport: dict | None = None) -> BilanCollecte:
    """Enregistre les offres d'une collecte et met l'historique à jour (une seule transaction).

    ``sources_ok`` : sources (ex. ``"jobboom"``) qui ont répondu ; seules leurs offres absentes deviennent
    « disparues ».
    """
    date = date or maintenant()
    bilan = BilanCollecte(recues=len(offres))
    with connexion:                                      # tout ou rien : une erreur annule la collecte
        for offre in offres:
            # Une offre fusionnée dans une autre (doublon) n'a plus sa propre ligne.
            for ancien in offre.doublons:
                if ancien == offre.id:
                    continue
                connexion.execute("DELETE FROM offres WHERE id = ?", (ancien,))
                # Le favori d'une offre devenue doublon passe à l'offre qui la remplace.
                connexion.execute("UPDATE OR IGNORE favoris SET offre_id = ? WHERE offre_id = ?", (offre.id, ancien))
                connexion.execute("DELETE FROM favoris WHERE offre_id = ?", (ancien,))
            existante = connexion.execute("SELECT active FROM offres WHERE id = ?", (offre.id,)).fetchone()
            valeurs = {nom: _valeur_sql(nom, getattr(offre, nom)) for nom in COLONNES}
            if existante is None:
                bilan.nouvelles += 1
                colonnes = COLONNES + ["premiere_vue", "derniere_vue", "active"]
                connexion.execute(
                    f"INSERT INTO offres ({', '.join(colonnes)}) VALUES ({', '.join('?' * len(colonnes))})",
                    [valeurs[c] for c in COLONNES] + [date, date, 1])
            else:
                bilan.mises_a_jour += 1
                bilan.reactivees += existante["active"] == 0
                affectations = ", ".join(_affectation(c) for c in COLONNES if c != "id")
                connexion.execute(
                    f"UPDATE offres SET {affectations}, derniere_vue = ?, active = 1 WHERE id = ?",
                    [valeurs[c] for c in COLONNES if c != "id"] + [date, offre.id])
        if sources_ok:
            marques = ", ".join("?" * len(sources_ok))
            curseur = connexion.execute(
                f"UPDATE offres SET active = 0 WHERE active = 1 AND derniere_vue < ? AND source IN ({marques})",
                [date, *sorted(sources_ok)])
            bilan.disparues = curseur.rowcount
        connexion.execute(
            "INSERT INTO collectes (date, sources_ok, recues, nouvelles, mises_a_jour, reactivees, disparues, rapport)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (date, json.dumps(sorted(sources_ok)), bilan.recues, bilan.nouvelles, bilan.mises_a_jour,
             bilan.reactivees, bilan.disparues, json.dumps(rapport, ensure_ascii=False) if rapport else None))
    return bilan


def ligne_vers_dict(ligne: sqlite3.Row) -> dict:
    """Ligne SQL → dictionnaire Python (listes JSON relues, 0/1 → False/True)."""
    donnees = dict(ligne)
    for nom in COLONNES_LISTES:
        donnees[nom] = json.loads(donnees.get(nom) or "[]")
    for nom in COLONNES_BOOLEENNES:
        if donnees.get(nom) is not None:
            donnees[nom] = bool(donnees[nom])
    if "active" in donnees:
        donnees["active"] = bool(donnees["active"])
    return donnees


def lister(connexion: sqlite3.Connection, actives_seulement: bool = True) -> list[dict]:
    """Toutes les offres, les plus récentes d'abord (date inconnue à la fin)."""
    requete = "SELECT * FROM offres"
    if actives_seulement:
        requete += " WHERE active = 1"
    requete += " ORDER BY date_publication IS NULL, date_publication DESC, id"
    return [ligne_vers_dict(l) for l in connexion.execute(requete)]


def derniere_collecte(connexion: sqlite3.Connection) -> dict | None:
    ligne = connexion.execute("SELECT * FROM collectes ORDER BY id DESC LIMIT 1").fetchone()
    if ligne is None:
        return None
    donnees = dict(ligne)
    donnees["sources_ok"] = json.loads(donnees["sources_ok"])
    donnees["rapport"] = json.loads(donnees["rapport"]) if donnees["rapport"] else None
    return donnees


def exporter_json(connexion: sqlite3.Connection, chemin: str | Path) -> Path:
    """Jeu de données publié dans le dépôt (``donnees/offres.json``) : offres actives, sans la base binaire."""
    offres = lister(connexion)
    document = {
        "date_export": maintenant(),
        "nombre": len(offres),
        "par_source": {s: sum(o["source"] == s for o in offres) for s in sorted({o["source"] for o in offres})},
        "offres": offres,
    }
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return chemin


# --- Favoris (offres sélectionnées par l'utilisateur) -------------------------------------------

def favoris(connexion: sqlite3.Connection) -> dict[str, str | None]:
    """Offres en favori → note personnelle (``None`` si aucune)."""
    return {l["offre_id"]: l["note"] for l in connexion.execute("SELECT offre_id, note FROM favoris")}


def ajouter_favori(connexion: sqlite3.Connection, offre_id: str, note: str | None = None) -> None:
    """Ajoute l'offre aux favoris (ou met sa note à jour). Une offre inconnue est refusée."""
    if connexion.execute("SELECT 1 FROM offres WHERE id = ?", (offre_id,)).fetchone() is None:
        raise KeyError(f"offre inconnue : {offre_id}")
    with connexion:
        connexion.execute(
            "INSERT INTO favoris (offre_id, ajoute_le, note) VALUES (?, ?, ?)"
            " ON CONFLICT(offre_id) DO UPDATE SET note = excluded.note",
            (offre_id, maintenant(), (note or "").strip() or None))


def retirer_favori(connexion: sqlite3.Connection, offre_id: str) -> None:
    with connexion:
        connexion.execute("DELETE FROM favoris WHERE offre_id = ?", (offre_id,))


def historique(connexion: sqlite3.Connection, limite: int = 20) -> list[dict]:
    """Dernières collectes, de la plus récente à la plus ancienne (sans le rapport détaillé)."""
    requete = ("SELECT date, sources_ok, recues, nouvelles, mises_a_jour, reactivees, disparues"
               " FROM collectes ORDER BY id DESC LIMIT ?")
    lignes = [dict(l) for l in connexion.execute(requete, (limite,))]
    for ligne in lignes:
        ligne["sources_ok"] = json.loads(ligne["sources_ok"])
    return lignes


# --- Profil (CV analysé et préférences) -------------------------------------------------------------

def enregistrer_profil(connexion: sqlite3.Connection, profil: dict, texte_cv: str | None = None,
                       nom_fichier: str | None = None) -> None:
    """Remplace le profil. Sans nouveau CV (``texte_cv`` absent), le texte du CV déjà importé est gardé."""
    with connexion:
        connexion.execute(
            "INSERT INTO profil (id, profil, texte_cv, nom_fichier, modifie_le) VALUES (1, ?, ?, ?, ?)"
            " ON CONFLICT(id) DO UPDATE SET profil = excluded.profil,"
            " texte_cv = COALESCE(excluded.texte_cv, texte_cv),"
            " nom_fichier = COALESCE(excluded.nom_fichier, nom_fichier), modifie_le = excluded.modifie_le",
            (json.dumps(profil, ensure_ascii=False), texte_cv, nom_fichier, maintenant()))


def lire_profil(connexion: sqlite3.Connection) -> dict | None:
    """``{"profil": {...}, "texte_cv": ..., "nom_fichier": ..., "modifie_le": ...}`` ou ``None``."""
    ligne = connexion.execute("SELECT * FROM profil WHERE id = 1").fetchone()
    if ligne is None:
        return None
    donnees = dict(ligne)
    donnees["profil"] = json.loads(donnees["profil"])
    del donnees["id"]
    return donnees


def effacer_profil(connexion: sqlite3.Connection) -> None:
    """Supprime le profil et le texte du CV de la base (bouton « Effacer mon CV » de l'application)."""
    with connexion:
        connexion.execute("DELETE FROM profil")

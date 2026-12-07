"""Lecture et analyse du CV : texte du fichier → profil (compétences, langues, formation).

Formats acceptés : PDF (texte, pas une image numérisée), Word (.docx) et texte (.txt, .md).

Confidentialité : le CV n'est jamais publié. Le fichier reste dans ``mes_documents/`` (exclu du dépôt)
ou est importé dans l'application ; le profil est gardé dans la base locale ``donnees/offres.db``,
elle aussi exclue du dépôt.

Rien n'est inventé : le profil ne contient que ce qui est écrit dans le CV. L'utilisateur peut ensuite
le corriger dans l'application (ajouter une compétence oubliée par la détection, en retirer une).
"""

from __future__ import annotations

import io
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from assistant.collecte.commun import espaces, sans_accents
from assistant.traitement.competences import detecter_competences

EXTENSIONS = (".pdf", ".docx", ".txt", ".md")

LANGUES = {
    "Français": re.compile(r"\b(?:francais|french)\b"),
    "Anglais": re.compile(r"\b(?:anglais|english)\b"),
    "Espagnol": re.compile(r"\b(?:espagnol|spanish|espanol)\b"),
}
BILINGUE = re.compile(r"\b(?:bilingue|bilingual)\b")

# Pièges évités : « déc. 2025 » est une date (pas un DEC), « maîtrise de Python » est une compétence
# (pas un diplôme), « Scrum Master » est un rôle.
FORMATIONS = {
    "DEC": re.compile(r"\bdec\b(?!\.?\s*\d)|\bdiplome\s+d'etudes\s+collegiales\b"),
    "AEC": re.compile(r"\baec\b(?!\.?\s*\d)|\battestation\s+d'etudes\s+collegiales\b"),
    "Baccalauréat": re.compile(r"\b(?:baccalaureat|bachelor)\b"),
    "Maîtrise": re.compile(r"\bmaitrise\s+(?:en|es)\b|\bmaster(?:'s)?\s+(?:of|in|en|degree)\b"),
    "DEP": re.compile(r"\bdep\b(?!\.?\s*\d)|\bdiplome\s+d'etudes\s+professionnelles\b"),
}


@dataclass
class Profil:
    """Ce que l'application sait du candidat. Rempli par ``analyser_cv``, puis corrigé par l'utilisateur."""

    competences: list[str] = field(default_factory=list)
    langues: list[str] = field(default_factory=list)
    formations: list[str] = field(default_factory=list)
    # Préférences : jamais déduites du CV, toujours choisies par l'utilisateur.
    postes_vises: list[str] = field(default_factory=list)     # ex. ["développeur", "support"]
    lieux: list[str] = field(default_factory=list)            # ex. ["Québec", "Lévis"]
    accepte_teletravail: bool = True
    type_recherche: str = "Tous"                               # "Tous", "Stages" ou "Emplois"

    def en_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def depuis_dict(cls, donnees: dict) -> "Profil":
        connus = {k: v for k, v in donnees.items() if k in cls.__dataclass_fields__}
        return cls(**connus)


def lire_cv(nom_fichier: str, contenu: bytes) -> str:
    """Texte du CV. Lève ``ValueError`` avec un message clair si le fichier ne peut pas être lu."""
    extension = Path(nom_fichier).suffix.lower()
    if extension not in EXTENSIONS:
        raise ValueError(f"format non pris en charge ({extension or 'sans extension'}) : utilisez PDF, Word (.docx) ou texte")
    try:
        if extension == ".pdf":
            from pypdf import PdfReader
            texte = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(contenu)).pages)
        elif extension == ".docx":
            from docx import Document
            document = Document(io.BytesIO(contenu))
            lignes = [p.text for p in document.paragraphs]
            for tableau in document.tables:                   # beaucoup de CV sont mis en page avec des tableaux
                for rangee in tableau.rows:
                    lignes.extend(cellule.text for cellule in rangee.cells)
            texte = "\n".join(lignes)
        else:
            try:
                texte = contenu.decode("utf-8-sig")
            except UnicodeDecodeError:
                texte = contenu.decode("cp1252")             # fichier texte enregistré par le Bloc-notes
    except ValueError:
        raise
    except Exception as erreur:                              # fichier abîmé ou mal nommé
        raise ValueError(f"impossible de lire ce fichier : {type(erreur).__name__}") from None
    texte = "\n".join(espaces(ligne) for ligne in texte.splitlines() if ligne.strip())
    if len(texte) < 50:
        raise ValueError("le fichier ne contient presque pas de texte (PDF numérisé en image ?) : "
                         "exportez votre CV en PDF depuis Word, ou utilisez le fichier .docx")
    return texte


def analyser_cv(texte: str) -> Profil:
    """Profil tiré du texte du CV : seulement ce qui y est écrit."""
    simple = sans_accents(texte).replace("’", "'")
    langues = [nom for nom, motif in LANGUES.items() if motif.search(simple)]
    if BILINGUE.search(simple):
        langues = sorted(set(langues) | {"Français", "Anglais"}, key=list(LANGUES).index)
    return Profil(
        competences=detecter_competences(texte),
        langues=langues,
        formations=[nom for nom, motif in FORMATIONS.items() if motif.search(simple)],
    )

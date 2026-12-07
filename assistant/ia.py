"""IA externe (facultative) : rédiger une lettre plus naturelle, sous contrôle anti-invention.

- Utilisée seulement si une clé ``ANTHROPIC_API_KEY`` est fournie (fichier ``.env``, jamais publié,
  ou variable d'environnement). Sans clé, l'application utilise la lettre par règles.
- **Ce qui est envoyé** : le texte du CV, l'offre (titre, entreprise, lieu, description) et la lettre
  par règles. L'application demande l'accord explicite de l'utilisateur avant chaque envoi.
- Le texte reçu passe ensuite par ``candidature.verifier`` : toute compétence, durée d'expérience ou
  diplôme absent du CV est signalé à l'utilisateur.
"""

from __future__ import annotations

import os
from pathlib import Path

from assistant.cv import Profil

RACINE = Path(__file__).resolve().parents[1]
MODELE_PAR_DEFAUT = "claude-haiku-5-5"
LONGUEUR_DESCRIPTION = 4000          # caractères de la description envoyés au maximum

CONSIGNES = """Tu aides un étudiant en informatique au Québec à écrire une lettre de motivation en français.
Règles absolues :
- N'utilise QUE les faits présents dans le CV fourni. N'invente aucune compétence, expérience, durée,
  diplôme, réalisation ni chiffre.
- Une compétence demandée par l'offre mais absente du CV peut seulement être présentée comme une
  compétence que le candidat est prêt à apprendre.
- Garde les coordonnées, la date, l'objet, la formule d'appel et la signature de la lettre de départ.
- Français soigné du Québec, vouvoiement, 250 à 350 mots, ton professionnel et sincère, sans formules creuses.
Réponds uniquement par le texte de la lettre, sans commentaire avant ni après."""


class IAIndisponible(Exception):
    """Clé absente, bibliothèque non installée, réseau ou service indisponible : message lisible."""


def lire_env(chemin: Path | None = None) -> dict[str, str]:
    """Lit un fichier ``.env`` simple (``NOM=valeur``), sans bibliothèque supplémentaire."""
    chemin = chemin or RACINE / ".env"
    valeurs: dict[str, str] = {}
    if not chemin.exists():
        return valeurs
    for ligne in chemin.read_text(encoding="utf-8").splitlines():
        ligne = ligne.strip()
        if ligne and not ligne.startswith("#") and "=" in ligne:
            nom, valeur = ligne.split("=", 1)
            valeurs[nom.strip()] = valeur.strip().strip('"').strip("'")
    return valeurs


def configuration(chemin_env: Path | None = None) -> tuple[str | None, str]:
    """(clé API ou None, modèle). La variable d'environnement a priorité sur le fichier .env."""
    env = lire_env(chemin_env)
    cle = os.environ.get("ANTHROPIC_API_KEY") or env.get("ANTHROPIC_API_KEY") or None
    modele = os.environ.get("ANTHROPIC_MODEL") or env.get("ANTHROPIC_MODEL") or MODELE_PAR_DEFAUT
    return cle, modele


def disponible(chemin_env: Path | None = None) -> bool:
    return configuration(chemin_env)[0] is not None


def message_utilisateur(offre: dict, profil: Profil, texte_cv: str, lettre_regles: str) -> str:
    description = (offre.get("description") or "(description non collectée)")[:LONGUEUR_DESCRIPTION]
    return (
        f"## Offre\nTitre : {offre['titre']}\nEntreprise : {offre.get('entreprise') or 'non précisée'}\n"
        f"Lieu : {offre.get('lieu') or 'non précisé'}\nDescription :\n{description}\n\n"
        f"## CV du candidat\n{texte_cv}\n\n"
        f"## Compétences vérifiées par le candidat\n{', '.join(profil.competences) or 'aucune'}\n\n"
        f"## Lettre de départ (faits exacts, style à améliorer)\n{lettre_regles}\n\n"
        "Réécris cette lettre pour la rendre plus naturelle et plus convaincante, en respectant les règles."
    )


def rediger_lettre(offre: dict, profil: Profil, texte_cv: str, lettre_regles: str, client=None,
                   chemin_env: Path | None = None) -> str:
    """Lettre réécrite par l'IA. Lève ``IAIndisponible`` avec un message clair en cas de problème.

    ``client`` : un client Anthropic déjà créé (les tests en passent un faux, sans réseau).
    """
    cle, modele = configuration(chemin_env)
    if client is None:
        if not cle:
            raise IAIndisponible("aucune clé ANTHROPIC_API_KEY : ajoutez-la dans le fichier .env (voir .env.example)")
        try:
            import anthropic
        except ImportError:
            raise IAIndisponible("bibliothèque « anthropic » non installée : pip install -r requirements.txt") from None
        client = anthropic.Anthropic(api_key=cle)
    try:
        reponse = client.messages.create(
            model=modele, max_tokens=1500, system=CONSIGNES,
            messages=[{"role": "user", "content": message_utilisateur(offre, profil, texte_cv, lettre_regles)}])
    except Exception as erreur:                    # réseau, clé refusée, quota, modèle inconnu…
        raise IAIndisponible(f"le service d'IA n'a pas répondu ({type(erreur).__name__})") from None
    texte = "".join(getattr(bloc, "text", "") for bloc in getattr(reponse, "content", []) or []).strip()
    if not texte:
        raise IAIndisponible("réponse vide du service d'IA")
    return texte

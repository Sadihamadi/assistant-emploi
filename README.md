# Assistant de recherche d'emploi et de candidature

Application locale qui accompagne un étudiant en informatique dans sa recherche d'emploi ou de stage, au Québec et au Canada. Elle couvre tout le parcours : de la collecte des offres jusqu'à la préparation du CV et de la lettre pour une offre choisie.

Projet de session du cours 420-SV2-OQ (Développement de services d'échanges de données), Collège O'Sullivan de Québec, automne 2026. Il est construit à partir des acquis du projet collaboratif [`jobs-insights`](https://github.com/chergreg/jobs-insights).

> **État :** en développement. Voir le [plan du projet](docs/plan.md) pour l'avancement étape par étape.

## Fonctionnalités prévues

1. **Collecte** sur 5 sources : Guichet-Emplois, Jobboom, Talent.com, Remotive et Jobillico.
2. **Traitement des données** : nettoyage, retrait des doublons, offres anciennes signalées, aucune valeur inventée.
3. **Recherche et filtres** : mots-clés, lieu, stage ou emploi, modalité, compétences, date ; favoris.
4. **Analyse du CV** et classement des offres, avec un score expliqué (compétences communes et manquantes).
5. **Aide à la candidature** : conseils pour le CV, lettre personnalisée, export Word ; rien n'est inventé.

## Installation

Python 3.12 ou plus récent.

```bash
git clone https://github.com/Sadihamadi/assistant-emploi.git
cd assistant-emploi
python -m venv .venv
# Windows : .venv\Scripts\activate    —    macOS / Linux : source .venv/bin/activate
pip install -r requirements.txt
```

**Configuration (facultative) :** copiez `.env.example` sous le nom `.env` pour activer l'IA externe. Sans ce fichier, l'application fonctionne entièrement avec ses règles.

## Utilisation

_Les commandes seront ajoutées au fil des étapes (collecte, interface)._

## Confidentialité

- Mettez votre vrai CV et votre lettre dans le dossier `mes_documents/`. Ce dossier n'est **jamais** publié : il est listé dans `.gitignore`.
- Les clés API vont dans `.env`, lui aussi exclu du dépôt.

## Réutilisation du projet collaboratif

_Section complétée à chaque étape : ce qui est repris de `jobs-insights`, de qui, et ce qui a été modifié._

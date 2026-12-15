# Assistant de recherche d'emploi et de candidature

Application locale qui accompagne un étudiant en informatique dans sa recherche d'emploi ou de stage, au Québec et au Canada. Elle couvre tout le parcours : de la collecte des offres jusqu'à la préparation du CV et de la lettre pour une offre choisie.

Projet de session du cours 420-SV2-OQ (Développement de services d'échanges de données), Collège O'Sullivan de Québec, automne 2026. Il est construit à partir des acquis du projet collaboratif [`jobs-insights`](https://github.com/chergreg/jobs-insights).

> **État :** fonctionnalités complètes (collecte, traitement, recherche, analyse du CV, aide à la candidature) et validées avec trois profils fictifs : voir le [bilan de validation](docs/validation.md). Voir le [plan du projet](docs/plan.md) pour l'avancement étape par étape.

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

### Lancer l'application

```bash
streamlit run app.py
```

L'application s'ouvre dans le navigateur (http://localhost:8501). Au premier lancement, la base est construite automatiquement à partir des offres déjà collectées (`donnees/brut/`) : aucune collecte n'est nécessaire pour commencer.

| Onglet | Contenu |
| --- | --- |
| 🔎 Offres | Liste des offres (20 par page), chiffres clés, détails, lien vers l'offre d'origine, bouton favori |
| 👤 Mon CV | Import du CV (PDF, Word, texte), profil détecté et modifiable, préférences de recherche |
| 🎯 Classement | Offres classées selon le profil, score sur 100 expliqué, compétences à développer |
| ✍️ Candidature | Pour une offre : adéquation, conseils pour adapter le CV, lettre de motivation, contrôle anti-invention, export Word |
| ⭐ Favoris | Offres sélectionnées, note personnelle pour chacune, export CSV pour Excel |
| 📊 Collecte | État de chaque source à la dernière collecte, historique (nouvelles, disparues…) |

**Filtres** (barre latérale) :
- mots-clés, sans tenir compte des accents ni des majuscules (dans le titre, l'entreprise, le lieu, la description et les compétences) ;
- stage ou emploi, lieu, source, modalité, compétences (toutes requises) et date de publication ;
- tri par date ou par pertinence (un mot trouvé dans le titre compte plus) ;
- offres anciennes et offres hors informatique : masquables, ou affichables sur demande.

**Actualiser** (barre latérale) : lance une collecte en ligne (environ 2 minutes), ou reconstruit la base sans Internet. Le journal de la collecte s'affiche dans l'onglet 📊 Collecte.

### Analyse du CV et classement

1. Dans **👤 Mon CV**, importez votre CV (ou cliquez sur « Essayer avec le CV d'exemple », une candidate fictive).
2. Vérifiez le profil détecté : compétences, langues, formation. Retirez une erreur, ajoutez un oubli.
3. Indiquez ce que vous cherchez : postes visés, lieux, télétravail, stage ou emploi. Ces préférences ne sont jamais déduites du CV.
4. Enregistrez, puis ouvrez **🎯 Classement**.

**Calcul du score (sur 100)** — une somme de points, sans boîte noire :

| Critère | Points | Règle |
| --- | :-: | --- |
| Compétences | 50 | Part des compétences de l'offre présentes dans le CV |
| Poste visé | 20 | Un des postes visés apparaît dans le titre |
| Stage ou emploi | 10 | L'offre correspond au type recherché |
| Lieu | 10 | Un des lieux choisis, ou télétravail accepté |
| Récence | 10 | Moins de 30 jours : 10 ; moins de 60 jours : 5 |

La part des compétences est calculée sur au moins 3 compétences : une seule compétence commune ne suffit pas à juger une offre.

- **Critère inconnu = moitié des points.** Par exemple, une offre sans description a des compétences inconnues : 25 points sur 50, et la mention « fiabilité faible ».
- **Critère sans objet = retiré du calcul.** Par exemple, si vous n'avez indiqué aucun lieu.
- **Alertes, sans points :** l'offre demande l'anglais mais le CV n'en parle pas, ou le poste est de niveau avancé (sénior, chef…).
- **Compétences à développer :** les compétences absentes du CV les plus demandées parmi vos 20 meilleures offres.

**Confidentialité :** le CV et le profil restent dans la base locale (`donnees/offres.db`, exclue du dépôt). Le bouton « Effacer mon CV » les supprime. Le seul CV publié est un exemple **fictif** : `docs/exemples/cv_exemple.txt`.

### Aide à la candidature

Dans **✍️ Candidature**, choisissez une offre (vos favoris d'abord, puis vos meilleures offres).

1. **Adéquation :** points forts (compétences demandées et présentes dans le CV, avec ou sans exemple concret) et points à améliorer (compétences absentes, compétences seulement listées, alertes).
2. **Adapter le CV :** une phrase d'accroche faite de faits du CV, l'ordre des compétences, les projets à mettre en avant. Pour chaque compétence absente : l'ajouter seulement si vous l'avez vraiment utilisée. Le tout est téléchargeable en Word.
3. **Lettre de motivation :**
   - **par règles, hors ligne :** construite uniquement avec les faits du CV et de l'offre. Une compétence demandée mais absente du CV est présentée comme « à apprendre », jamais comme acquise ;
   - **avec l'IA (facultatif) :** si une clé `ANTHROPIC_API_KEY` est dans `.env`, l'IA réécrit la lettre pour un style plus naturel. Il faut cocher votre accord avant chaque envoi : le CV et l'offre sont transmis au service ;
   - la lettre reste modifiable, et se télécharge en Word ou en texte.

**Contrôle anti-invention** (`candidature.verifier`), appliqué à toute lettre, qu'elle vienne des règles, de l'IA ou de vos modifications :
- une compétence revendiquée qui n'est pas dans le CV (« je n'ai pas encore utilisé X » reste permis) ;
- un nombre d'années d'expérience que le CV ne donne pas ;
- un diplôme absent du CV.

### Collecter les offres (actualisation)

Depuis la racine du projet :

```bash
python collecter.py                                  # 5 sources, 1 page et 5 fiches par source
python collecter.py --sites guichet remotive --pages 2 --fiches 10
python collecter.py --sans-cache                     # retélécharge tout (le cache dure 24 h)
```

| Option | Défaut | Rôle |
| --- | --- | --- |
| `--sites` | toutes | `guichet`, `jobboom`, `jobillico`, `talent`, `remotive` |
| `--pages` | `1` | Pages de résultats lues par source |
| `--fiches` | `5` | Fiches détaillées ouvertes par source (description, entreprise, lieu) |
| `--sans-cache` | non | Ignore le cache disque |
| `--respecter-robots` | non | Lit et applique `robots.txt` |
| `--dossier` | `donnees/brut` | Dossier des fichiers produits |

**Sortie :**

| Fichier | Contenu | Publié ? |
| --- | --- | :-: |
| `donnees/brut/offres_<source>.json` | Offres de chaque source, telles que collectées | oui |
| `donnees/brut/rapport_collecte.json` | État de chaque source : `ok`, `vide` ou `erreur` | oui |
| `donnees/offres.db` | Base SQLite de l'application, avec l'historique | non (recréée au besoin) |
| `donnees/offres.json` | **Jeu de données traité** : offres actives, prêtes à l'emploi | oui |

**Sans Internet :** `python collecter.py --depuis-brut` reconstruit la base à partir de `donnees/brut/`. C'est utile après un `git clone`, ou si le réseau tombe pendant la démonstration.

**Durée :** environ 2 minutes avec les valeurs par défaut. Le Guichet-Emplois impose 5 secondes entre deux requêtes.

**Si une source est en panne :** les autres continuent. Son état apparaît dans le résumé, avec un message court (ex. « connexion impossible »). Un fichier déjà collecté n'est jamais remplacé par un fichier vide.

### Sources

| Source | Méthode | Délai | Particularité |
| --- | --- | :-: | --- |
| Guichet-Emplois | Recherche HTML + fiches RDFa | 5 s | 14 codes CNP du domaine TI, Québec |
| Jobboom | Catégorie TI + fiches JSON-LD | 2 s | Offres commanditées repérées |
| Jobillico | Recherche HTML + fiches JSON-LD | 3 s | Lieu et entreprise seulement dans la fiche |
| Talent.com | Recherche JSON-LD + fiches | 2 s | Coordonnées GPS |
| Remotive | API JSON publique | 5 s | Télétravail ; offres ouvertes au Canada seulement |

**Règles communes à toutes les sources :**
- un `User-Agent` honnête (`assistant-emploi/0.1 (projet etudiant, …)`) : l'application ne se fait jamais passer pour un navigateur ;
- un délai fixe entre deux requêtes au même site et un cache de 24 h. Remotive demande au plus 4 appels par jour : il n'y en a qu'un par collecte, et il est gardé en cache ;
- un arrêt propre si le site refuse (401, 403 ou 429), sans aucun contournement ;
- rien d'inventé : une information absente reste vide.

### Traitement des données

Après chaque collecte, `collecter.py` traite les offres dans cet ordre :

| Étape | Module | Ce qui est fait |
| :-: | --- | --- |
| 1 | `traitement/nettoyage.py` | Espaces, texte vide → `None`, province en code (« , QC » → `QC`), date vérifiée |
| 2 | `traitement/regroupement.py` | Doublons fusionnés : même numéro, ou même titre, entreprise et ville sur deux diffuseurs différents |
| 3 | `traitement/competences.py` | Compétences TI et statut de stage lus dans le titre et la description |
| 4 | `traitement/nettoyage.py` | Domaine TI : l'offre relève-t-elle de l'informatique ? La raison est gardée |
| 5 | `stockage.py` | Base SQLite : offres nouvelles, déjà connues, revenues ou disparues |

**Règles de qualité :**
- **Rien d'inventé.** Le nettoyage corrige la forme, jamais le fond : une province inconnue reste vide.
- **Rien de perdu.** Si une collecte n'a pas rouvert la fiche d'une offre, la description déjà enregistrée est gardée.
- **Hors TI ne veut pas dire supprimé.** La recherche « informatique » de Jobillico renvoie aussi des postes de mécanicien ou de vendeur. Ces offres sont gardées, mais marquées hors TI et masquées par défaut.
- **« Disparue » seulement si on en est sûr.** Une offre devient inactive seulement si sa source a répondu à la collecte sans la montrer. Si un site est en panne, ses offres restent actives.
- **Ancienneté.** Une offre publiée il y a plus de 60 jours est signalée (Jobboom garde des offres de 2023).

### Tests

Hors ligne, sans aucun appel réseau, depuis la racine du projet :

```bash
python -m unittest discover -s tests -t . -v
```

## Validation

L'application a été testée de bout en bout avec **trois candidats fictifs**, aux profils différents (développement Web, soutien informatique, données), sur les 55 offres TI réelles de la collecte du 30 novembre 2026. Ce test a permis de corriger 4 problèmes (score, lettre, fiabilité, explication du filtre), chacun couvert par un test.

Détails, résultats et limites : [`docs/validation.md`](docs/validation.md).

## Documentation

| Document | Contenu |
| --- | --- |
| [`docs/plan.md`](docs/plan.md) | Choix techniques, étapes et journal du projet |
| [`docs/validation.md`](docs/validation.md) | Validation avec trois profils fictifs, problèmes corrigés, limites |
| [`docs/demo.md`](docs/demo.md) | Scénario de la démonstration et plan B |

## Confidentialité

- Mettez votre vrai CV et votre lettre dans le dossier `mes_documents/`. Ce dossier n'est **jamais** publié : il est listé dans `.gitignore`.
- Les clés API vont dans `.env`, lui aussi exclu du dépôt.

## Réutilisation du projet collaboratif

| Partie | Reprise de | Modifications |
| --- | --- | --- |
| `assistant/collecte/outils.py` | Mon livrable 3 (`equipe/dan/livrable3`) | Nouveau `User-Agent`, délais pour Remotive et Jobillico, cache dans `donnees/cache` |
| `guichet_emplois.py`, `jobboom.py`, `talent.py` | Mon livrable 3 | Intégrés au paquet `assistant.collecte`, lancés par `collecter.py` |
| `commun.py`, `jsonld.py`, `modele.py` | Mon livrable 3 | Aucune (imports seulement) |
| `remotive.py` | API étudiée par le prof, Kandet, Hugo et Elvira ; filtre « ouvert au Canada » d'Elvira | Province laissée vide (télétravail), un seul appel par jour |
| `jobillico.py` | URL de recherche de Mamadou et Hugo ; liens et JSON-LD de Hugo et Elvira | `User-Agent` honnête (Hugo imitait un navigateur), aucun « QC » par défaut |
| Tests et fixtures | Mon livrable 3 | Fixtures ajoutées pour Remotive et Jobillico |
| `traitement/regroupement.py`, `traitement/competences.py` | Mon livrable 3 (lots 6 et 10) ; motifs de compétences de Hugo et du prof | Aucune (imports seulement) |
| Filtre « domaine TI » | Idée d'Elvira, Hugo et Mamadou | Règles réécrites, raison affichée, offres gardées et non supprimées |
| Ancienneté des offres | Idée d'Elvira et de Mamadou (« fraîcheur ») | Signalement après 60 jours ; date inconnue = pas ancienne |
| Historique (nouvelles et disparues) | Idée de Kandet et de Mamadou | Dans SQLite ; « disparue » seulement si la source a répondu |
| Interface de recherche | Idée des pages HTML de Kandet, Mamadou et Elvira | Application Streamlit ; filtres testés hors ligne dans `assistant/recherche.py` |
| Analyse du CV et score | Idée de l'analyse de CV de Kandet et de Mamadou | Score par critères écrit pour ce projet ; critère inconnu = moitié des points |
| Lettre et conseils CV | Idée de l'aide à la candidature de Kandet et de Mamadou (piste 4 du projet) | Lettre par règles, IA facultative avec accord, contrôle anti-invention écrit pour ce projet |

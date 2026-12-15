# Plan du projet — Assistant de recherche d'emploi et de candidature

Projet de session, cours 420-SV2-OQ (Développement de services d'échanges de données), Collège O'Sullivan de Québec, automne 2026. Professeur : Grégory Borelli. Travail individuel.

**Remise :** mercredi 16 décembre 2026, 8 h (Moodle), avec présentation orale et démonstration en direct le même jour.

## Objectif

Une application locale qui accompagne un étudiant en informatique, au Québec et au Canada, sur tout le parcours :

1. **Collecter** des offres sur au moins 5 sources.
2. **Traiter** les données : nettoyer, normaliser, retirer les doublons, ne rien inventer, garder la source.
3. **Rechercher, filtrer et sélectionner** des offres.
4. **Analyser le CV** et classer les offres, avec un score expliqué.
5. **Aider à la candidature** : améliorer le CV et la lettre pour une offre, sans inventer de compétences.
6. **Tout intégrer** dans une seule application, lancée par une commande.

## Choix techniques (validés le 2026-11-30)

| Sujet | Choix | Pourquoi |
| --- | --- | --- |
| Langage | Python 3.12+ | Acquis du projet `jobs-insights` ; mêmes outils que les collecteurs |
| Interface | **Streamlit** | Tout en Python, filtres, import de fichiers et téléchargements prêts à l'emploi |
| Stockage | **SQLite** (`donnees/offres.db`) + export JSON publié | Une seule base, filtres rapides, historique ; le JSON permet de démarrer sans collecte |
| Sources | Guichet-Emplois, Jobboom, Talent.com, **Remotive** (API), **Jobillico** | Les 3 premières viennent de mon livrable 3 ; Remotive et Jobillico ont été étudiées par l'équipe |
| Analyse du CV et classement | **Règles explicables** | Chaque point du score peut être justifié |
| CV et lettre | **Règles + IA en option** | Fonctionne sans clé ; avec une clé dans `.env`, une IA rédige mieux, sous contrôle anti-invention |
| Tests | `unittest`, hors ligne, avec des pages enregistrées (*fixtures*) | Méthode du projet collaboratif ; aucune dépendance au réseau |

## Architecture visée

```
assistant-emploi/
├── app.py                  # Interface Streamlit (point d'entrée)
├── collecter.py            # Collecte en ligne de commande (actualisation documentée)
├── assistant/
│   ├── modele.py           # Modèle d'offre (inspiré de JobOffer)
│   ├── collecte/           # Un module par source + outils réseau communs
│   ├── traitement/         # Nettoyage, compétences, doublons, fraîcheur
│   ├── stockage.py         # Base SQLite et recherche
│   ├── cv.py               # Lecture et analyse du CV
│   ├── classement.py       # Score de correspondance expliqué
│   └── candidature.py      # Conseils CV, lettre, contrôle anti-invention
├── tests/                  # Tests hors ligne + fixtures
├── donnees/                # offres.json (publié) ; base et cache (non publiés)
├── docs/                   # Plan, réutilisation, validation
└── mes_documents/          # Mon vrai CV et ma lettre : JAMAIS publiés (.gitignore)
```

## Étapes

Chaque étape se termine par : tests verts, mise à jour de ce plan, commit, puis relecture ensemble (fichiers clés et 3 questions d'oral).

| # | Étape | Dates visées | Contenu | Critère (points) | État |
| :-: | --- | --- | --- | --- | :-: |
| 0 | Démarrage | 30 nov. | Dépôt, plan, README de base, `.gitignore`, `.env.example`, `requirements.txt` | GitHub (10) | ✅ |
| 1 | Collecte, 5 sources | 1-3 déc. | Reprise de mes 3 scrapers ; ajout de Remotive et Jobillico ; une source en panne n'arrête pas les autres ; `collecter.py` | Collecte (10) | ✅ |
| 2 | Données | 3-4 déc. | SQLite, normalisation, doublons, fraîcheur, nouvelles et disparues, export JSON | Traitement (10) | ✅ |
| 3 | Interface : offres | 5-7 déc. | Liste, fiche détaillée, recherche, filtres, favoris, lien vers l'offre, bouton « Actualiser » | Recherche (10) | ✅ |
| 4 | CV et classement | 8-9 déc. | Import PDF, Word ou texte, profil détecté et modifiable, score expliqué | Analyse du CV (10) | ✅ |
| 5 | Aide à la candidature | 10-12 déc. | Adéquation CV et offre, points forts et à améliorer, CV adapté, lettre, contrôle anti-invention, export Word | Assistance (15) | ✅ |
| 6 | Validation et oral | 13-15 déc. | Validation avec 3 profils fictifs, README final, diapositives, scénario de démo | Validation (5), pairs (20) | ✅ |

Le 15 décembre sert de marge : on n'ajoute plus de fonctionnalités, on vérifie seulement.

## Règles du projet (rappel de l'énoncé)

- Ne jamais publier de clé API, de secret, de vrai CV ni de lettre avec des données personnelles.
- Ne jamais inventer : une information absente reste vide, et une compétence absente du CV n'est jamais ajoutée.
- Respecter les sites : un `User-Agent` honnête, un délai entre les requêtes, l'arrêt propre sur 401, 403 ou 429, aucun contournement.
- Faire des commits réguliers, avec des messages clairs.
- Indiquer dans la documentation ce qui est repris du projet collaboratif.
- Soigner le français : chaque faute coûte 0,5 %.

## Journal

| Date | Étape | Ce qui a été fait |
| --- | :-: | --- |
| 2026-11-30 | 0 | Lecture de l'énoncé, choix techniques, plan, structure du dépôt |
| 2026-11-30 | 1 | 5 sources dans `assistant/collecte/` (3 reprises de mon L3, Remotive et Jobillico ajoutées), `collecter.py`, rapport de collecte, 121 tests hors ligne |
| 2026-12-06 | 2 | Traitement (nettoyage, doublons, compétences, stage, domaine TI, ancienneté), base SQLite avec historique, `--depuis-brut`, jeu de données `donnees/offres.json` (64 offres, 55 TI) ; 174 tests |
| 2026-12-07 | 3 | Interface Streamlit (`app.py`) : onglets Offres, Favoris, Collecte ; filtres et recherche sans accents (`assistant/recherche.py`) ; favoris avec note et export CSV ; actualisation depuis l'application ; test de fumée avec un faux Streamlit ; 191 tests |
| 2026-12-07 | 4 | Lecture du CV (`assistant/cv.py` : PDF, Word, texte), profil modifiable, score sur 100 par critères (`assistant/classement.py`), onglets « Mon CV » et « Classement », CV d'exemple fictif ; correction : un critère inconnu vaut la moitié des points (une offre presque vide obtenait 100) ; 215 tests |
| 2026-12-07 | — | Interface en français (textes d'invite, bouton « Deploy » masqué), titres avec majuscule |
| 2026-12-07 | 5 | Aide à la candidature (`assistant/candidature.py`) : adéquation, conseils CV, lettre par règles (élision « d'analyste », phrases du CV recollées), contrôle anti-invention ; IA facultative avec accord (`assistant/ia.py`) ; onglet « Candidature », export Word ; 239 tests |
| 2026-12-15 | 6 | Validation avec 3 profils fictifs (`docs/validation.md`) : 4 problèmes corrigés (une compétence ne suffit plus pour 50 points, « étudiant(e) » seulement si le CV le dit, case « offres fiables », raison du filtre TI) ; 241 tests |
| 2026-12-15 | 6 | Diapositives (13), scénario de démonstration (`docs/demo.md`) |

### Étape 1 — à vérifier par Dan sur son PC (réseau)
- [x] `python collecter.py` : les 5 sources répondent-elles ? → oui, 5 « ok »
- [x] Jobillico : les liens et le JSON-LD des fixtures correspondent-ils au vrai site ? → oui, 11 offres réelles. Sinon, enregistrer une vraie page dans `tests/fixtures/` (Ctrl+S) et ajuster.
- [x] Remotive : combien d'offres « ouvertes au Canada » ? → 10 (collecte du 2026-11-30 : 64 offres, 5 sources « ok »)

### Constats sur la 1re collecte réelle (2026-11-30)
- Guichet-Emplois : 24 offres sur 25 viennent de Talent.com (partenaire) ; leur fiche n'a pas de description complète. Ce n'est pas un bug.
- Jobillico : la recherche « informatique » renvoie aussi des postes hors TI (mécanicien, vendeur) → filtre « domaine TI » (étape 2).
- Jobboom : 3 offres de plus de 60 jours, dont une de 2023 → signalement de l'ancienneté (étape 2).

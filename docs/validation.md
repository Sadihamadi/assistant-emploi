# Validation de l'application

Date : 15 décembre 2026. Données : collecte réelle du 30 novembre 2026 (64 offres sur 5 sources, 55 du domaine TI), fichier [`donnees/offres.json`](../donnees/offres.json).

> **Important : les trois candidats sont fictifs.** Aucun CV réel n'a été utilisé ni publié. Les profils ont été construits pour tester trois situations différentes. Leurs CV sont dans [`docs/exemples/`](exemples/).

## Méthode

Pour chaque profil :
1. import du CV (texte) et vérification du profil détecté ;
2. saisie des préférences : postes visés, lieux, télétravail, stage ou emploi ;
3. lecture des 3 meilleures offres du classement ;
4. lettre de motivation par règles pour la 1re offre, puis contrôle anti-invention.

Pour reproduire ces résultats : onglet « 👤 Mon CV », importer le fichier du profil, saisir ses préférences, puis ouvrir « 🎯 Classement » et « ✍️ Candidature ».

## Les trois profils

| Profil | Ville | Formation | Recherche | Postes visés |
| --- | --- | --- | --- | --- |
| [Daniel Fictif](exemples/cv_daniel_fictif.txt) | Québec | DEC (finissant) | Stage | développeur, programmeur, web |
| [Emmanuella Fictive](exemples/cv_emmanuella_fictive.txt) | Montréal | AEC terminée | Emploi | technicien(ne), soutien, support |
| [Kevin Fictif](exemples/cv_kevin_fictif.txt) | Gatineau | Bac. en cours | Stage | données, data, analyste |

## Lecture des CV

| Profil | Compétences détectées | Langues | Formation |
| --- | :-: | --- | --- |
| Daniel | 14 sur 14 | français, anglais, espagnol | DEC |
| Emmanuella | 7 sur 7 | français, anglais, espagnol | AEC |
| Kevin | 8 sur 8 | français, anglais, espagnol | DEC, baccalauréat |

Toutes les compétences écrites dans les trois CV ont été reconnues, sans faux positif.

## Problèmes trouvés et corrigés

### 1. Une seule compétence suffisait pour avoir tous les points
- **Constat :** quand une seule compétence était repérée dans une offre et présente dans le CV, l'offre obtenait 50 points sur 50 (« 1 sur 1 »). Pour Kevin, « Remote Office Assistant » arrivait en 1re place grâce à Excel seulement. Pour Emmanuella, une offre avec une seule compétence commune arrivait à 90 / 100.
- **Correction :** la part des compétences est calculée sur au moins 3 compétences. Une seule compétence commune donne maintenant 17 points sur 50.
- **Test ajouté :** `test_une_seule_competence_ne_suffit_pas`.

### 2. Une diplômée présentée comme « étudiante »
- **Constat :** la lettre d'Emmanuella commençait par « Étudiante en informatique », alors que son AEC est terminée. La règle supposait qu'un diplôme dans le CV veut dire « étudiant ».
- **Correction :** « étudiant(e) » n'est écrit que si le CV le dit (« étudiant », « finissant », « en cours »). Sinon, la lettre commence par « Je vous présente ma candidature… ».
- **Test ajouté :** `test_etudiant_seulement_si_le_cv_le_dit`.

### 3. Des offres peu documentées en tête du classement
- **Constat :** pour Daniel, les 3 premières offres viennent du Guichet-Emplois, relayées par un site partenaire, sans description. Leur critère « compétences » est inconnu (25 points sur 50), et leur score de 55 est donc peu fiable.
- **Correction :** l'onglet « Classement » propose la case « Seulement les offres fiables ».
- **Pour aller plus loin :** collecter avec plus de fiches (`--fiches 10`).

### 4. Explication du filtre TI erronée
- **Constat :** « Conseiller aux ventes » était expliqué comme un « métier d'ingénierie ».
- **Correction :** l'explication est devenue « autre métier (vente, ingénierie, réseaux sociaux) ».

## Résultats après corrections

| Profil | 1re offre | Score | Compétences communes | Contrôle de la lettre |
| --- | --- | :-: | --- | :-: |
| Emmanuella | Technicien en informatique (Québec) | 78 | Active Directory, Windows, PowerShell | ✅ rien d'inventé |
| Kevin | Analyste en informatique (Québec) | 58 | Azure, Git, Linux, Power BI, Python, SQL | ✅ rien d'inventé |
| Daniel | Développeur de logiciels (Guichet-Emplois) | 55 | inconnues (pas de description) | ✅ rien d'inventé |

**Extrait de la lettre d'Emmanuella** (produite par les règles, sans IA) :

> Votre offre demande notamment Active Directory, Windows et PowerShell. Ce sont des compétences que j'ai déjà mises en pratique. J'ai par exemple travaillé sur : « Soutien de niveau 1 pour 150 employés : création de comptes dans Active Directory, installation de postes Windows, migration des boîtes courriel vers Microsoft 365 » […]. Je n'ai pas encore travaillé avec SQL, mais je suis prête à me former rapidement.

- Les exemples viennent mot pour mot du CV.
- SQL, demandé par l'offre mais absent du CV, est présenté comme « à apprendre », jamais comme acquis.
- **Contrôle anti-invention :** si on ajoute à la main « J'ai 5 ans d'expérience avec Kubernetes et un baccalauréat », l'application signale 3 problèmes.

## Limites constatées (non corrigées)

| Limite | Cause | Piste |
| --- | --- | --- |
| Presque aucun stage (1 offre sur 55) | Collecte de décembre ; recherches générales, sans le mot « stage » | Ajouter une recherche « stage informatique » par source |
| Aucune offre à Ottawa ou Gatineau | Recherches réglées sur le Québec (province QC, ville de Québec) | Rendre la province et la ville configurables |
| Lieu peu important dans le score | 10 points sur 100 : les compétences dominent | Choix assumé ; à pondérer selon l'utilisateur |
| Pas de test avec un CV réel | Aucun CV réel n'était disponible pour ce test | Refaire le parcours avec un vrai CV, gardé dans `mes_documents/` |

## Conclusion

Les trois parcours complets (CV → profil → classement → lettre → contrôle) fonctionnent. La validation a permis de corriger 4 problèmes, chacun couvert par un test. Les lettres produites ne contiennent aucune information absente des CV. Les limites restantes concernent surtout la **collecte** (stages, autres villes), et non l'analyse.

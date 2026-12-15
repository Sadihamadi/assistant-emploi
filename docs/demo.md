# Scénario de la démonstration (environ 4 minutes)

## Avant l'oral (la veille ou le matin)

1. `git pull`, puis `python -m unittest discover -s tests -t .` : **241 tests OK**.
2. `python collecter.py --depuis-brut` : la base est prête, **sans Internet**.
3. `streamlit run app.py` : l'application est ouverte dans le navigateur, sur l'onglet 🔎 Offres.
4. Dans 👤 Mon CV, cliquer sur « Effacer mon CV » s'il y a un ancien profil, pour partir de zéro pendant la démo.
5. Garder `docs/exemples/cv_emmanuella_fictive.txt` sous la main (explorateur de fichiers ouvert).

**Ne pas lancer de collecte en ligne pendant l'oral** : elle prend 1 à 3 minutes. On montre seulement le bouton et l'onglet 📊 Collecte.

## Déroulé

| Temps | Onglet | Action | Ce qu'il faut dire |
| :-: | --- | --- | --- |
| 0:00 | 🔎 Offres | Montrer les chiffres (64 offres, 55 TI) | « Collecte réelle sur 5 sources, 9 offres hors informatique masquées. » |
| 0:30 | 🔎 Offres | Mots-clés « informatique », lieu « Québec » ; ouvrir « Détails » ; ☆ Favori | « La recherche ignore les accents ; chaque offre garde le lien vers le site d'origine. » |
| 1:00 | 📊 Collecte | Montrer l'état des 5 sources et l'historique | « Une source en panne n'arrête pas les autres. » |
| 1:20 | 👤 Mon CV | Importer le CV d'Emmanuella ; vérifier ; postes « technicien, soutien, support », lieu « Montréal », Emplois ; Enregistrer | « Le CV n'est jamais publié. Les préférences ne sont jamais déduites du CV. » |
| 2:00 | 🎯 Classement | Lire la 1re offre : score, raisons, « À développer » | « Chaque point du score est expliqué. Un critère inconnu vaut la moitié des points. » |
| 2:40 | ✍️ Candidature | Choisir la 1re offre ; points forts et à améliorer ; « Rédiger la lettre » | « Les exemples viennent mot pour mot du CV ; SQL est présenté comme à apprendre. » |
| 3:20 | ✍️ Candidature | Ajouter dans la lettre « J'ai 5 ans d'expérience avec Kubernetes. » | « Le contrôle anti-invention signale la compétence et la durée. » |
| 3:50 | ✍️ Candidature | Télécharger la lettre en Word | « Le candidat repart avec un document prêt à relire. » |

## Plan B

| Problème | Solution |
| --- | --- |
| Pas d'Internet en classe | Rien à faire : la démo n'utilise pas Internet |
| L'application ne démarre pas | Montrer les captures d'écran ; lancer les tests en direct (241 OK) |
| Base vide | `python collecter.py --depuis-brut`, puis rafraîchir la page |
| Question sur une collecte en ligne | Montrer l'onglet 📊 Collecte (rapport du 30 novembre) et la commande `python collecter.py` |

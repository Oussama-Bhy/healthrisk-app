# Travailler à plusieurs sans se marcher dessus

## Règles d'or
1. **Une branche par objectif** : `feature/obj01-screening`, `feature/obj09-followup`, etc.
2. **Ne modifiez que votre dossier** `apps/objectives/objXX_.../` (et `templates/objXX_.../` si besoin).
3. Un changement dans le code partagé (`ml_engine`, `patients`, `accounts`, `core`,
   `templates/base.html`) passe par une **pull request** relue par un autre membre.
4. Jamais de commit direct sur `main`. Jamais de données patients réelles, de `.env`,
   de `db.sqlite3` ni de gros modèles dans git (le `.gitignore` les exclut).

## Premier jour
```bash
git checkout main && git pull
git checkout -b feature/obj04-remote-monitoring
# ... travail ...
python manage.py test
git add apps/objectives/obj04_remote_monitoring
git commit -m "obj04: écran de saisie des mesures"
git push -u origin feature/obj04-remote-monitoring   # puis ouvrir une pull request
```

## Modèles de base de données
Vos modèles vont dans `models.py` de votre module. Ensuite :
`python manage.py makemigrations obj04_remote_monitoring` (nom de votre module) et
commitez le fichier de migration. En cas de conflit de migrations entre deux modules,
chacun a ses propres migrations donc il n'y en a normalement pas.

## Même protocole d'évaluation pour tous
Seed `42`, mêmes découpages, mêmes 6 métriques (accuracy, precision, recall, F1, AUC,
AUPRC), résultats dans un fichier unique `dataset, modèle, métriques`.

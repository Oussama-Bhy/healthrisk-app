# Suivi du risque - Projet Advanced Machine Learning

Base Django pour le projet basé sur l'article *A comparative evaluation of machine
learning ensemble approaches for disease prediction using multiple datasets*
(Mahajan et al., Health and Technology, 2024).

L'application fournit le socle commun (comptes, patients, historique, moteur de
prédiction, API). Chaque membre développe **un objectif** dans son propre module.

## Démarrage rapide

```bash
git clone <URL_DU_DEPOT>
cd healthrisk-app
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # optionnel en local
python manage.py migrate
python manage.py createsuperuser
python manage.py download_data     # datasets D9 (auto) et D1 (manuel, voir data/README.md)
python manage.py train_baseline --disease diabetes
python manage.py runserver
```

Ouvrir http://127.0.0.1:8000. Lancer les tests : `python manage.py test`.

## Démo en une commande

Pour préparer une machine (objectifs 1, 3, 4, 9 et 10) :

```bash
python manage.py migrate
python manage.py setup_demo
```

La commande télécharge ce qui peut l'être sans compte (D9, D8), entraîne les modèles qui manquent et crée un médecin
(`docteur_demo`) et un patient (`patient_demo`) reliés l'un à l'autre. Elle affiche les mots de passe une seule fois
(aléatoires, ou `--password`). Les fichiers qui demandent un compte (D1, Framingham, CDC, Kaggle no-show) sont
indiqués comme manquants avec leur nom exact : placez-les dans `data/` et relancez. Options : `--skip-train`,
`--skip-download`, `--skip-accounts`, `--retrain`, `--reset-passwords`. Elle refuse de tourner avec `DJANGO_DEBUG=0`
(sauf `--force`) : les comptes de démonstration sont réservés à un poste local.

## Assistant IA local (branche `souha`)

L'assistant fonctionne sans Ollama en **mode limité**, avec des réponses prédéfinies et des informations issues de sources. Pour utiliser le modèle conversationnel local en français et en anglais :

1. Installez [Ollama](https://ollama.com/download) et lancez l'application ou le service Ollama.
2. Dans un terminal, téléchargez le modèle (environ 1 Go, une seule fois) :

   ```bash
   ollama pull qwen2.5:1.5b
   ```

3. Dans le dossier du projet, sur la branche `souha`, installez les dépendances et démarrez Django :

   ```bash
   git checkout souha
   pip install -r requirements.txt
   python manage.py migrate
   python manage.py runserver
   ```

4. Ouvrez http://127.0.0.1:8000 et cliquez sur **Assistant du site**. La langue est détectée automatiquement.

Ollama doit rester en cours d'exécution sur `127.0.0.1:11434` ; `ollama list` permet de vérifier que le modèle est installé. Le modèle n'est pas inclus dans Git et doit être téléchargé sur chaque ordinateur. S'il est absent ou inaccessible, l'assistant affiche une indication et utilise son mode limité. Le premier chargement peut être plus lent. L'assistant est un prototype, pas un outil de diagnostic ; ses réponses peuvent être incorrectes et doivent être vérifiées auprès d'un professionnel de santé. Ne saisissez pas de données médicales personnelles.

## Structure

```
config/                    réglages Django et URLs racine
apps/
  accounts/                utilisateur avec rôle (patient, médecin, institution)
  patients/                Patient + Consultation (historique des scores)
  ml_engine/               TOUT ce qui touche aux modèles
    features.py              variables de chaque maladie (diabète, cœur, rein)
    predictor.py             predict_risk(), what_if(), explain()
    artifacts/               modèles entraînés (.joblib, non versionnés)
    management/commands/     train_baseline
  core/                    accueil, tableau de bord, catalogue des objectifs
  objectives/
    obj01_screening/ ... obj09_followup/    un module par objectif
templates/  static/  data/
```

## Comment le moteur de prédiction fonctionne

Tout passe par une seule fonction :

```python
from apps.ml_engine.predictor import predict_risk, what_if

predict_risk("diabetes", {"age": 52, "bmi": 31, "glucose": 140})
# {"probability": 0.41, "risk_level": "moderate",
#  "contributions": {"glucose": 0.17, ...}, "source": "heuristic" | "model", ...}
```

- Sans modèle entraîné, une règle simple de démonstration répond (`source: "heuristic"`),
  donc l'application tourne dès le premier jour.
- Dès qu'un fichier `apps/ml_engine/artifacts/<maladie>.joblib` existe, il est utilisé
  (`source: "model"`). Format attendu :
  `joblib.dump({"model": estimateur_avec_predict_proba, "feature_names": [...]}, chemin)`.
- Datasets choisis (article Mahajan et al.) : **D9** (Pima) pour le diabète et **D1** (Heart Disease
  Comprehensive) pour le cœur. Détails, nettoyage et téléchargement dans `data/README.md`.
- Entraîner le modèle : `python manage.py train_baseline --disease diabetes` (6 métriques de
  l'article, validation croisée 5x5, doublons supprimés, imputation dans chaque fold).
- `kidney` n'a pas encore de dataset : il reste en mode démonstration (règle simple).
- L'explication actuelle (`explain`) est indépendante du modèle. Le module SHAP la
  remplace en gardant le même format de retour `{variable: effet}`.
- Les seuils de risque sont dans `RISK_THRESHOLDS` (`config/settings.py`). Ils sont
  volontairement bas : manquer un malade coûte plus cher qu'une fausse alerte.

API JSON (utilisateur connecté) : `POST /ml/api/predict/<maladie>/` avec un corps JSON.
Maladies disponibles : `diabetes` (D9), `heart` (D1), `kidney` (démo, pas de dataset). Pour en ajouter, modifier `features.py`.

## Les objectifs

Le site n'affiche que les objectifs de notre groupe (`"active": True` dans `apps/core/objectives_catalog.py`). Les autres
restent dans le catalogue, car chaque module s'y cherche par son numéro, mais ils sont masqués et appartiennent à d'autres
groupes.

| N° | Module | Recommandé | Affiché |
|----|--------|-----------|---------|
| 1 | `obj01_screening` : dépistage précoce en médecine générale (cœur et diabète) | oui | oui |
| 2 | `obj02_triage` : priorisation aux urgences | | non |
| 3 | `obj03_self_assessment` : auto-évaluation du risque | oui | oui |
| 4 | `obj04_remote_monitoring` : suivi à distance (diabète) | oui | oui |
| 5 | `obj05_exams` : aide à la décision pour les examens | | non |
| 6 | `obj06_skin` : pré-analyse des lésions de la peau | | non |
| 7 | `obj07_prevention` : campagnes de prévention | | non |
| 8 | `obj08_insurance` : programmes pour assurances | | non |
| 9 | `obj09_followup` : suivi personnalisé du risque | oui | oui |
| 10 | `obj10_no_show` : prédiction des rendez-vous manqués | oui | oui |

Remplissez le propriétaire dans le `README.md` de votre module. Détails du travail
d'équipe dans `CONTRIBUTING.md`.

## Exigences communes (issues du PDF des objectifs)

- Aide à la décision : le modèle assiste le professionnel, il ne pose pas de diagnostic.
- Priorité au rappel (recall) : seuil réglé pour limiter les faux négatifs.
- Protection des données : données de santé sensibles, pas de données réelles dans git.
- Explicabilité : chaque prédiction affiche ses facteurs explicatifs.


## Le parcours patient et clinique

Deux sessions : le **patient** (auto-évaluation, prise de rendez-vous, suivi à distance) et la **clinique** (médecin, secrétaire :
agenda avec risque d'absence, dépistage, suivi personnalisé). Le risque d'absence de l'objectif 10 est calculé à la réservation, avec
l'historique du patient lu dans la base. Détail du scénario et des sources de chaque donnée : `apps/journey/README.md`.
Après un `git pull`, lancer `python manage.py migrate` (nouveau rôle « secrétaire » et table des rendez-vous), puis `python manage.py setup_demo`.

# Objective 1: Dépistage précoce en médecine générale

Aide le médecin généraliste à repérer tôt les patients à risque de maladie cardiaque ou de diabète, avec un
modèle de stacking, pour orienter plus vite les examens et la prise en charge. Outil d'aide à la décision :
il ne pose pas de diagnostic.

- **Users:** médecins généralistes (comptes `doctor` ou staff ; les patients reçoivent une erreur 403)
- **Datasets (hors article):** Framingham (4 238 patients, maladie coronarienne à 10 ans) et
  CDC Diabetes Health Indicators (UCI id 891, 253 680 personnes, enquête BRFSS 2015)
- **Owner:** rayen boughrara (reprise du travail de l'équipe, refait dans l'architecture Django du dépôt)
- **URL:** `/objectives/screening/` (connexion obligatoire)

## How to run it

```
# 1. Mettre les deux CSV dans data/ (ils sont ignorés par git, ne jamais les commiter) :
#    data/framingham.csv
#    data/diabetes_binary_health_indicators_BRFSS2015.csv   (UCI 891, version complète à ~14 % de diabétiques)
# 2. Migration de la table des dépistages
python manage.py migrate
# 3. Entraîner (cœur : ~1 min ; diabète : quelques minutes), écrit results/*.csv|json
#    et apps/ml_engine/artifacts/screening_heart.joblib / screening_diabetes.joblib (non versionnés)
python manage.py train_screening
#    ou un seul modèle : python manage.py train_screening --kind heart
# 4. Lancer le site et ouvrir /objectives/screening/
python manage.py runserver
# Tests
python manage.py test apps.objectives.obj01_screening
```

Sans modèle entraîné, la page s'ouvre et indique la commande à lancer. Le fichier CDC « 50/50 » est refusé
(il est équilibré par construction, les probabilités seraient fausses).

## Le parcours du médecin (8 étapes)

connexion → dossier → saisie contrôlée → analyse → résultat → « Pourquoi ? » → décision → suivi (rappel).

| Étape | Dans le code |
|---|---|
| Connexion | comptes du site, rôle médecin ou staff (`views.doctor_required`) |
| Dossier | code de référence interne (lettres, chiffres, tirets), **jamais de nom** (`forms.ScreeningForm`) |
| Saisie contrôlée | bornes plausibles, tension systolique > diastolique, fumeur cohérent, IMC calculé (`forms.py`, `data.build_rows`) |
| Analyse, résultat | `modeling.predict_one` : probabilité calibrée + niveau (faible / à surveiller / à explorer) |
| Pourquoi ? | `modeling.explain` : chaque valeur remplacée par la valeur typique, variation du score en points |
| Décision, suivi | `models.ScreeningEvaluation` : décision du médecin + date de rappel, visibles par ce médecin seul |

## What is in this folder

| File | Role |
|---|---|
| `data.py` | Chargement Framingham / CDC, tranches d'âge CDC, conversion de la saisie du médecin. No Django. |
| `modeling.py` | 5 modèles, validation croisée, seuil à 80 % de rappel, 6 métriques, bootstrap, sous-groupes, prédiction. No Django. |
| `training.py`, `management/commands/train_screening.py` | Pipeline d'entraînement et sa commande. |
| `models.py`, `migrations/` | `ScreeningEvaluation` (décision + suivi). |
| `forms.py`, `views.py`, `advice.py`, `templates/`, `static/` | L'écran du médecin. |
| `results/` | `comparison_<kind>.csv`, `subgroups_<kind>.csv`, `summary_<kind>.json`. |
| `tests.py`, `test_pipeline.py` | Tests de l'écran (Django) et des données / modèles (Python pur). |

## Méthode

- Seed 42, mêmes 6 métriques que l'équipe (accuracy, precision, recall, F1, AUC, AUPRC).
- 20 % des données forment un jeu de **test** laissé de côté ; comparaison des modèles par validation croisée
  stratifiée à 5 plis sur les 80 % restants.
- **Seuil de dépistage** : le plus haut seuil qui détecte 80 % des futurs malades (scores hors pli).
  Precision, recall, F1 et accuracy sont donnés à ce seuil. AUC et AUPRC n'en dépendent pas.
- Tous les modèles sont **calibrés** (isotonique ou sigmoïde) : « 23 % » veut dire environ 23 patients sur 100.
- Modèles : régression logistique, Random Forest, HistGradientBoosting, **stacking** (RF + HGB + LR, méta-régression
  logistique, déployé comme le demande l'objectif) et une **référence clinique** (régression logistique sur
  quelques variables classiques) pour vérifier ce que les autres variables apportent.
- Diabète « mode précoce » : seulement ce que le médecin a lors d'une première consultation (tension, cholestérol,
  IMC, tabac, activité, alcool, sexe, âge). **Pas de glycémie** : le but est de décider qui envoyer faire le test.
  La tension et le cholestérol saisis sont convertis en indicateurs « élevé » du CDC (≥ 140/90 ou traitement ou
  hypertension connue ; cholestérol ≥ 240 mg/dL).

## Résultats (cœur, Framingham, 4 238 patients, 15,2 % de cas)

Validation croisée 5 plis, seuil à 80 % de rappel (moyenne ± écart-type sur les plis, détail dans `results/comparison_heart.csv`) :

| Modèle | AUC | AUPRC | Précision au seuil | AUC test |
|---|---|---|---|---|
| Stacking (déployé) | 0,732 ± 0,026 | 0,368 | 0,224 | 0,693 |
| Régression logistique | 0,733 ± 0,026 | 0,367 | 0,230 | 0,699 |
| Référence clinique (7 variables) | 0,732 ± 0,029 | 0,351 | 0,224 | 0,701 |
| Random Forest | 0,723 ± 0,027 | 0,342 | 0,226 | 0,683 |
| Gradient Boosting (HGB) | 0,703 ± 0,026 | 0,340 | 0,205 | 0,652 |

À lire honnêtement :
- Le stacking **ne fait pas mieux** que la régression logistique ni que la référence clinique à 7 variables
  (écart d'AUC −0,0002). On le déploie parce que l'objectif le demande, pas parce qu'il gagne.
- À 80 % de rappel, seulement ~22 % des patients signalés tomberont malades. Le test donne un rappel de 0,79
  (IC 95 % 0,73 à 0,87) et une AUC de 0,69 (IC 0,65 à 0,74).
- **Rappel par groupe (test)** : 27 % avant 45 ans, 79 % de 45 à 55 ans, 98 % après 55 ans (mais 95 % des plus de 55 ans sont signalés,
  donc le seuil n'y trie presque plus). Femmes 74 %, hommes 83 %. Un score faible chez un patient jeune ne rassure pas.
- Calibration (hors pli) : Brier 0,116, erreur de calibration (ECE) 0,024.

## Résultats (diabète, CDC, sous-échantillon aléatoire de 60 000 personnes, 13,8 % de cas)

Même protocole (`results/comparison_diabetes.csv`). Sans glycémie, avec 8 variables :

| Modèle | AUC | AUPRC | Précision au seuil | AUC test |
|---|---|---|---|---|
| Stacking (déployé) | 0,799 ± 0,008 | 0,374 | 0,268 | 0,803 |
| Gradient Boosting (HGB) | 0,799 ± 0,008 | 0,374 | 0,271 | 0,804 |
| Random Forest | 0,798 ± 0,008 | 0,373 | 0,268 | 0,802 |
| Régression logistique | 0,792 ± 0,008 | 0,350 | 0,261 | 0,798 |
| Référence clinique (âge, IMC, tension) | 0,773 ± 0,008 | 0,319 | 0,248 | 0,782 |

- Ici le stacking apporte quelque chose par rapport à la référence clinique (+0,025 d'AUC, +0,055 d'AUPRC), mais pas par
  rapport à un seul Gradient Boosting : les deux sont à égalité (écart bien inférieur à l'écart-type).
- Test : rappel 0,79 (IC 95 % 0,78 à 0,81), précision 0,27 (0,26 à 0,29), AUC 0,80 (0,79 à 0,81). Calibration : Brier 0,101, ECE 0,001.
- Rappel par groupe (test) : 47 % avant 45 ans, 75 % de 45 à 55 ans, 86 % après 55 ans ; femmes 78 %, hommes 81 %.
  Comme pour le cœur, le dépistage rate surtout les patients jeunes.
- Le sous-échantillonnage (60 000 sur 253 680 lignes, `--max-rows 0` pour tout prendre) garde la même prévalence.

## Ce qui a changé par rapport à la première version (application Flask)

- Plus de compte codé en dur ni de `SECRET_KEY` par défaut : comptes et rôles du site.
- Un médecin ne voit et ne modifie que **ses** dépistages (404 sinon). Bouton de suppression d'un dossier.
- Plus de champ « dossier » en texte libre (risque d'y écrire un nom) : code de référence validé.
- Les 6 métriques de l'équipe, un jeu de test, des intervalles de confiance et une analyse par sous-groupe.
- Rien n'est téléchargé pendant l'entraînement : les CSV sont placés à la main dans `data/`.

## Limites

- Données Framingham : une seule ville américaine, patients de 32 à 70 ans (avertissement affiché hors de cette tranche).
- Données CDC : enquête déclarative de 2015, elles montrent qui **a déjà** un diabète, pas qui en aura un.
- Pas de rein : aucun jeu de données de créatinine retenu (le catalogue le mentionnait).
- À revalider sur la patientèle réelle avant tout usage clinique.

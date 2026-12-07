# Datasets

Raw datasets are **not** committed (`data/*.csv` is in `.gitignore`). Each member
downloads them once. Both come from Table 2 of the article (Mahajan et al., 2024).

| Disease | Article ID | Expected file name | Rows | Target | How to get it |
|---|---|---|---|---|---|
| Diabète | **D9** (Pima Indians) | `data/D9_pima_diabetes.csv` | 768 | `Outcome` | `python manage.py download_data` |
| Cœur | **D1** (Heart Disease, Comprehensive) | `data/D1_heart_comprehensive.csv` | 1190 | `target` | Manual download (below) |
| Diabète (symptômes, objectif 3) | **D8** (Early stage diabetes risk, UCI) | `data/D8_early_diabetes.csv` | 520 | `class` | `python manage.py download_data --disease diabetes_symptoms`, or manual from UCI (id 529) |

## D1 (heart): manual download
Get `heart_statlog_cleveland_hungary_final.csv` from the IEEE DataPort page
"Heart Disease Dataset (Comprehensive)" (free IEEE login, DOI 10.21227/dz4t-cm36),
or from a Kaggle copy of the same file, and save it as `data/D1_heart_comprehensive.csv`.
Expected columns: `age, sex, chest pain type, resting bp s, cholesterol, fasting blood sugar,
resting ecg, max heart rate, exercise angina, oldpeak, ST slope, target`.

Do **not** use D3 (Lapp, 1025 rows) with this model: its codes differ (chest pain 0-3 instead
of 1-4). The 918-row Kaggle "Heart Failure Prediction" file is this same dataset after removing
duplicates, but with text-coded columns (ATA, NAP, ...), so it will not load here.

## D8 (symptoms, objective 3)
File `diabetes_data_upload.csv` from UCI (id 529). Yes/No, Male/Female and Positive/Negative text is converted
to 1/0 by the loader. Collected from patients of one hospital in Bangladesh (selection bias).

**D8 findings (real file, checked by us):**
- 520 rows, **269 exact duplicates**, 251 distinct rows (positive rate 0.689). Keeping the duplicates gives
  97.6% accuracy (the usual published figure); removing them gives about 90%.
- Sex is a sampling artifact: 88% of the unique female rows are positive vs 58% of the male rows. A model
  trained with sex said a woman with NO symptom has an 82% risk. Age gave erratic scores (34% at 35 years,
  11% at 50, 61% at 65, with no symptom). **Objective 3 therefore uses the 14 symptoms only.**
- Duplicates are judged on the full original row (all 17 columns), never on the model's columns only:
  two people with the same symptoms but a different age are different people.

## Known data problems (handled in code, see `apps/ml_engine/datasets.py`)
- **D9:** a 0 in glucose, blood pressure, insulin or BMI means "not measured". These become
  missing values and are imputed by the median inside each CV fold. Insulin is missing for
  about half of the rows.
- **D1:** 272 exact duplicate rows (dropped, otherwise one patient lands in both train and test),
  172 zero cholesterol values and 1 zero blood pressure (treated as missing).

## Train the model the app uses
```bash
python manage.py download_data
python manage.py train_baseline --disease diabetes
python manage.py train_baseline --disease heart
```
Each run prints the 6 article metrics (mean +/- std over 5x5 stratified CV) and saves
`apps/ml_engine/artifacts/<disease>.joblib`, which `predict_risk()` picks up automatically.
The model files are not in git: share them through a drive, or retrain (about a minute).

## Reference results (baseline stacking, 5x5 stratified CV, seed 42, real files)

| Dataset | Rows used | Accuracy | Precision | Recall | F1 | AUC | AUPRC |
|---|---|---|---|---|---|---|---|
| D9 diabetes | 768 | 0.768 | 0.704 | 0.582 | 0.635 | 0.843 | 0.732 |
| D1 heart (duplicates dropped) | 918 of 1190 | 0.864 | 0.858 | 0.904 | 0.880 | 0.927 | 0.928 |
| D8 symptoms only (duplicates dropped) | 251 of 520 | 0.899 | 0.924 | 0.933 | 0.928 | 0.955 | 0.981 |

**Duplicates inflate the article's D1 scores.** Same model, 5x3 CV, only the duplicate rows differ:
with the 272 duplicates kept, accuracy 0.928 / AUC 0.961; with them dropped, accuracy 0.865 /
AUC 0.926. The article reports 92-96% accuracy on D1, which matches the "duplicates kept" figure.
This is consistent with leakage (copies of the same patient in train and test), but we do not know
the article's exact split, so present it as a likely explanation, not proof.

**Recall on D9 is low** (0.58 at the default 0.5 cut-off: about 4 diabetic patients in 10 are
missed). This is why the app flags "moderate" risk from 0.25 (`RISK_THRESHOLDS`). The article
reports accuracies around 71-80% on D9, so the accuracy is in the same range.

## UCI hospital readmission (research only)

Clore, Cios, DeShazo and Strack (2014), Diabetes 130-US Hospitals (1999–2008), DOI https://doi.org/10.24432/C5230J, CC BY 4.0. Download the original archive from https://archive.ics.uci.edu/dataset/296/diabetes-130-us-hospitals-for-years-1999-2008, extract `diabetic_data.csv` to `data/uci296/`, and run:

```
python manage.py train_readmission
```

This is a separate 30-day readmission target, not a diagnosis or longitudinal diabetes progression model. The experiment excludes death and hospice dispositions, and splits by patient into train, validation, and test groups. The decision threshold is chosen on validation data only. The CSV and model artifact are not committed.

On the original file (SHA256 0689e7ec031237dc63031b938805c48377748761a3b26acab621567afa24df97; seed 42; 99,343 encounters after exclusions), held-out accuracy was 0.729, recall 0.398, precision 0.179, ROC AUC 0.628 and AUPRC 0.194. Prevalence was 0.112, so the all-negative baseline achieves about 0.888 accuracy. Despite exceeding 70%, this is not an adequate clinical model and is presented as research only. The information available at discharge and population transportability must be evaluated before further use.

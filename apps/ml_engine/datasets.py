"""How each raw CSV from the article maps onto the app's feature names.

Chosen datasets (both from Mahajan et al., 2024, Table 2):
  - diabetes -> D9  "Diabetes prediction with the KNN algorithm" (Pima, 768 rows)
  - heart    -> D1  "Heart Disease Dataset (Comprehensive)" (1190 rows, 11 features)

Column names are normalised (lower case, non-alphanumerics -> "_") before matching,
so "Chest pain type" and "chest_pain_type" are the same thing.

WARNING for heart: only the D1 coding is supported. D3 (Lapp, 1025 rows) uses
different codes (cp 0-3, slope 0-2) and must NOT be fed to this model.
"""
import re
from pathlib import Path

import pandas as pd
from django.conf import settings

from .features import DISEASES, feature_names

DATASETS = {
    "diabetes": {
        "article_id": "D9",
        "filename": "D9_pima_diabetes.csv",
        "target": ["outcome"],
        "aliases": {
            "pregnancies": ["pregnancies"],
            "glucose": ["glucose"],
            "blood_pressure": ["bloodpressure", "blood_pressure"],
            "insulin": ["insulin"],
            "bmi": ["bmi"],
            "diabetes_pedigree": ["pedigree", "diabetespedigreefunction", "diabetes_pedigree_function", "diabetes_pedigree"],
            "age": ["age"],
        },
        # Pima files without a header row use this order:
        "headerless_columns": ["pregnancies", "glucose", "bloodpressure", "skinthickness",
                               "insulin", "bmi", "diabetespedigreefunction", "age", "outcome"],
        # In Pima a 0 here is physically impossible: it means "not measured".
        "zero_is_missing": ["glucose", "blood_pressure", "insulin", "bmi"],
        "download_url": "https://raw.githubusercontent.com/npradaschnor/Pima-Indians-Diabetes-Dataset/master/diabetes.csv",
        "manual": "Kaggle: 'Diabetes prediction system with KNN algorithm' (Mahgoub), or any copy of the Pima dataset.",
    },
    "diabetes_symptoms": {
        "article_id": "D8",
        "filename": "D8_early_diabetes.csv",
        "target": ["class"],
        "aliases": {
            # age and gender exist in the file but are not used (see features.py)
            "polyuria": ["polyuria"],
            "polydipsia": ["polydipsia"],
            "sudden_weight_loss": ["sudden_weight_loss"],
            "weakness": ["weakness"],
            "polyphagia": ["polyphagia"],
            "genital_thrush": ["genital_thrush"],
            "visual_blurring": ["visual_blurring"],
            "itching": ["itching"],
            "irritability": ["irritability"],
            "delayed_healing": ["delayed_healing"],
            "partial_paresis": ["partial_paresis"],
            "muscle_stiffness": ["muscle_stiffness", "muscle_stiness"],
            "alopecia": ["alopecia"],
            "obesity": ["obesity"],
        },
        "headerless_columns": None,
        "zero_is_missing": [],  # no missing values in D8
        "download_url": "https://archive.ics.uci.edu/static/public/529/data.csv",
        "manual": ("UCI 'Early Stage Diabetes Risk Prediction' (id 529), file diabetes_data_upload.csv, "
                   "https://archive.ics.uci.edu/dataset/529 , or the Kaggle copy 'Early Stage Diabetes Risk Prediction'."),
    },
    "heart": {
        "article_id": "D1",
        "filename": "D1_heart_comprehensive.csv",
        "target": ["target"],
        "aliases": {
            "age": ["age"],
            "sex": ["sex"],
            "chest_pain_type": ["chest_pain_type"],
            "resting_bp": ["resting_bp_s", "resting_bp"],
            "cholesterol": ["cholesterol"],
            "fasting_blood_sugar": ["fasting_blood_sugar"],
            "resting_ecg": ["resting_ecg"],
            "max_heart_rate": ["max_heart_rate"],
            "exercise_angina": ["exercise_angina"],
            "oldpeak": ["oldpeak"],
            "st_slope": ["st_slope"],
        },
        "headerless_columns": None,
        # D1 stores missing values as 0 (172 zero cholesterol values, 1 zero blood pressure).
        "zero_is_missing": ["cholesterol", "resting_bp"],
        "download_url": None,
        "manual": ("The 918-row Kaggle 'Heart Failure Prediction' file is the same patients after "
                   "removing duplicates but with text-coded columns: it does not load here. D1 is the IEEE DataPort 'Heart Disease Dataset (Comprehensive)', file "
                   "heart_statlog_cleveland_hungary_final.csv (free IEEE login), also mirrored on Kaggle."),
    },
}


# Text codes found in questionnaire datasets (D8 uses Yes/No, Male/Female, Positive/Negative).
TEXT_CODES = {"yes": 1, "no": 0, "male": 1, "female": 0, "m": 1, "f": 0,
              "positive": 1, "negative": 0, "true": 1, "false": 0}


def _to_numeric(series):
    """Numbers stay numbers; 'Yes'/'No'-style text is mapped through TEXT_CODES.

    Checks "is it numeric?" instead of "is it object?" because recent pandas
    versions store text in a dedicated string dtype, not `object`.
    """
    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(series, errors="coerce")
    text = series.astype(str).str.strip().str.lower()
    mapped = text.map(TEXT_CODES)
    return mapped.where(mapped.notna(), pd.to_numeric(text, errors="coerce"))


def _norm(name):
    return re.sub(r"[^a-z0-9]+", "_", str(name).strip().lower()).strip("_")


def dataset_path(disease):
    return Path(settings.BASE_DIR) / "data" / DATASETS[disease]["filename"]


def _read(path, cfg):
    raw = pd.read_csv(path, header=None, dtype=str)
    first = raw.iloc[0].tolist()
    try:  # a first row made only of numbers means "no header"
        [float(v) for v in first]
        has_header = False
    except ValueError:
        has_header = True
    if has_header:
        df = pd.read_csv(path)
    else:
        cols = cfg.get("headerless_columns")
        if not cols or len(cols) != raw.shape[1]:
            raise ValueError(f"{path.name} has no header row and its {raw.shape[1]} columns are unknown.")
        df = pd.read_csv(path, header=None, names=cols)
    df.columns = [_norm(c) for c in df.columns]
    return df


def load_dataset(disease, path=None, drop_duplicates=True):
    """Return (X, y, info). X has exactly the app's feature columns, NaN where missing."""
    if disease not in DATASETS:
        raise ValueError(f"No dataset configured for {disease!r}. Configured: {list(DATASETS)}")
    cfg = DATASETS[disease]
    path = Path(path) if path else dataset_path(disease)
    if not path.exists():
        raise FileNotFoundError(
            f"{path} not found. Put the CSV there (see data/README.md). Source: {cfg['manual']}"
        )
    df = _read(path, cfg)
    n_raw = len(df)

    # Duplicates are judged on the FULL original row (every column of the file), not only on the
    # columns the model uses: two people with the same symptoms but a different age or sex are
    # different people, not duplicates.
    n_dup = 0
    if drop_duplicates:
        dup = df.duplicated(keep="first")
        n_dup = int(dup.sum())
        df = df[~dup]

    X = pd.DataFrame(index=df.index)
    for feat in feature_names(disease):
        match = next((a for a in cfg["aliases"][feat] if a in df.columns), None)
        if match is None:
            raise ValueError(
                f"Column for {feat!r} not found (looked for {cfg['aliases'][feat]}). "
                f"Columns in file: {list(df.columns)}. Fix `aliases` in apps/ml_engine/datasets.py."
            )
        X[feat] = _to_numeric(df[match])

    target = next((t for t in cfg["target"] if t in df.columns), None)
    if target is None:
        raise ValueError(f"Target column not found (looked for {cfg['target']}). Columns: {list(df.columns)}")
    y = _to_numeric(df[target])

    for col in cfg["zero_is_missing"]:
        X.loc[X[col] == 0, col] = float("nan")

    keep = y.notna()
    X, y = X[keep], y[keep].astype(int)

    info = {
        "article_id": cfg["article_id"], "file": path.name, "rows_raw": n_raw, "rows_used": len(X),
        "duplicates_dropped": n_dup, "missing_per_column": {c: int(X[c].isna().sum()) for c in X if X[c].isna().any()},
        "positive_rate": round(float(y.mean()), 3),
    }
    return X.reset_index(drop=True), y.reset_index(drop=True), info

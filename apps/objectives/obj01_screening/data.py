"""Data loading, cleaning and input conversion for objective 1 (early screening). No Django import.

Two screening models share one doctor form:
  * heart    : Framingham (4 238 patients, 10-year coronary heart disease), measured values (blood pressure,
               cholesterol, BMI...), 14 features.
  * diabetes : CDC Diabetes Health Indicators (UCI 891, 253 680 people), "early mode": only what a GP can
               collect at a first visit. Glucose is deliberately NOT used: the point is to decide WHO should be
               sent for a glucose test.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

# apps/objectives/obj01_screening/data.py -> parents[3] is the project root
DATA_DIR = Path(__file__).resolve().parents[3] / "data"
FRAMINGHAM_FILES = ["framingham.csv"]
CDC_FILES = ["diabetes_binary_health_indicators_BRFSS2015.csv", "cdc_diabetes.csv", "diabetes.csv"]

HEART_TARGET = "TenYearCHD"
HEART_FEATURES = ["male", "age", "currentSmoker", "cigsPerDay", "BPMeds", "prevalentStroke", "prevalentHyp",
                  "diabetes", "totChol", "sysBP", "diaBP", "BMI", "heartRate", "glucose"]
# Compact "clinical reference" (classic risk-score ingredients) used to check the stacking really adds something.
HEART_REFERENCE = ["age", "male", "sysBP", "totChol", "currentSmoker", "diabetes", "BMI"]

DIABETES_TARGET = "Diabetes_binary"
DIABETES_FEATURES = ["HighBP", "HighChol", "BMI", "Smoker", "PhysActivity", "HvyAlcoholConsump", "Sex", "Age"]
DIABETES_REFERENCE = ["Age", "BMI", "HighBP"]

KINDS = {
    "heart": {"label": "Cœur (risque de maladie coronarienne à 10 ans)", "features": HEART_FEATURES, "target": HEART_TARGET,
              "reference": HEART_REFERENCE, "age_column": "age"},
    "diabetes": {"label": "Diabète (type 2)", "features": DIABETES_FEATURES, "target": DIABETES_TARGET,
                 "reference": DIABETES_REFERENCE, "age_column": "Age"},
}

FEATURE_LABELS = {
    "male": "Sexe masculin", "age": "Âge", "currentSmoker": "Fumeur", "cigsPerDay": "Cigarettes par jour",
    "BPMeds": "Traitement antihypertenseur", "prevalentStroke": "Antécédent d'AVC", "prevalentHyp": "Hypertension connue",
    "diabetes": "Diabète connu", "totChol": "Cholestérol total", "sysBP": "Tension systolique", "diaBP": "Tension diastolique",
    "BMI": "IMC", "heartRate": "Fréquence cardiaque", "glucose": "Glycémie",
    "HighBP": "Hypertension", "HighChol": "Cholestérol élevé", "Smoker": "Fumeur", "PhysActivity": "Activité physique",
    "HvyAlcoholConsump": "Forte consommation d'alcool", "Sex": "Sexe masculin", "Age": "Tranche d'âge",
}

AGE_BANDS = ["18-24", "25-29", "30-34", "35-39", "40-44", "45-49", "50-54", "55-59", "60-64", "65-69", "70-74", "75-79", "80+"]


def age_band(age: float) -> int:
    """CDC 'Age' code: 1 = 18-24, 2 = 25-29, ... 13 = 80 and over."""
    if age < 25:
        return 1
    return int(min(13, (int(age) - 25) // 5 + 2))


def find_file(names, directory=None) -> Path | None:
    directory = Path(directory) if directory else DATA_DIR
    for n in names:
        if (directory / n).exists():
            return directory / n
    return None


def load_framingham(path=None):
    """Return (X, y, info). Exact duplicate rows are dropped; missing values stay missing (imputed in the pipeline)."""
    path = Path(path) if path else find_file(FRAMINGHAM_FILES)
    if path is None or not Path(path).exists():
        raise FileNotFoundError("framingham.csv introuvable : copiez-le dans data/ (voir data/README.md).")
    raw = pd.read_csv(path)
    missing = [c for c in HEART_FEATURES + [HEART_TARGET] if c not in raw.columns]
    if missing:
        raise ValueError(f"Colonnes manquantes dans {Path(path).name} : {missing}")
    df = raw.drop_duplicates()
    X = df[HEART_FEATURES].astype(float).reset_index(drop=True)
    y = df[HEART_TARGET].astype(int).reset_index(drop=True)
    info = {"dataset": "Framingham (10-year CHD)", "rows": int(len(df)), "rows_raw": int(len(raw)),
            "duplicates_dropped": int(len(raw) - len(df)), "positive_rate": round(float(y.mean()), 4),
            "missing_share": {c: round(float(X[c].isna().mean()), 3) for c in X.columns if X[c].isna().any()}}
    return X, y, info


def load_cdc(path=None, max_rows=None, seed=42):
    """Return (X, y, info) for the CDC file (full BRFSS2015 version, ~14% positive).

    The '50/50 split' version is refused: it is balanced by construction, so its probabilities would be wrong."""
    path = Path(path) if path else find_file(CDC_FILES)
    if path is None or not Path(path).exists():
        raise FileNotFoundError(
            "Fichier CDC introuvable. Téléchargez « CDC Diabetes Health Indicators » (UCI id 891) et copiez "
            "diabetes_binary_health_indicators_BRFSS2015.csv dans data/.")
    raw = pd.read_csv(path)
    missing = [c for c in DIABETES_FEATURES + [DIABETES_TARGET] if c not in raw.columns]
    if missing:
        raise ValueError(f"Colonnes manquantes dans {Path(path).name} : {missing}")
    rate = float((raw[DIABETES_TARGET] > 0).mean())
    if rate > 0.30:
        raise ValueError(f"{Path(path).name} semble équilibré 50/50 (taux de diabète {rate:.0%}). Utilisez la version "
                         "complète (diabetes_binary_health_indicators_BRFSS2015.csv, ~14 %), sinon les probabilités seraient fausses.")
    df = raw[DIABETES_FEATURES + [DIABETES_TARGET]]
    n_all = len(df)
    if max_rows and len(df) > max_rows:
        df = df.sample(n=max_rows, random_state=seed)   # random subsample, same prevalence
    X = df[DIABETES_FEATURES].astype(float).reset_index(drop=True)
    y = (df[DIABETES_TARGET] > 0).astype(int).reset_index(drop=True)
    info = {"dataset": "CDC Diabetes Health Indicators (BRFSS 2015)", "rows": int(len(df)), "rows_raw": int(n_all),
            "positive_rate": round(float(y.mean()), 4), "subsampled": bool(max_rows and n_all > max_rows)}
    return X, y, info


def load_kind(kind: str, csv_path=None, max_rows=None):
    if kind == "heart":
        return load_framingham(csv_path)
    if kind == "diabetes":
        return load_cdc(csv_path, max_rows=max_rows)
    raise ValueError(f"kind inconnu : {kind}")


# ---------------------------------------------------------------- doctor inputs -> model rows
def bmi_from(height_cm: float, weight_kg: float) -> float:
    return round(weight_kg / ((height_cm / 100.0) ** 2), 1)


def build_rows(inp: dict) -> dict:
    """Convert the doctor's measured values into one row per model.

    inp keys: age, male (0/1), smoker, cigs_per_day, bp_meds, stroke, hypertension, diabetes_known,
    tot_chol (mg/dL), sys_bp, dia_bp (mmHg), bmi, heart_rate (opt), glucose (mg/dL, opt), phys_activity, heavy_alcohol.
    Returns {"heart": row, "diabetes": row or None, "warnings": [...]}. Raises ValueError on impossible values."""
    age = float(inp["age"])
    if not 18 <= age <= 110:
        raise ValueError("L'âge doit être compris entre 18 et 110 ans.")
    sys_bp, dia_bp = float(inp["sys_bp"]), float(inp["dia_bp"])
    if sys_bp <= dia_bp:
        raise ValueError("La tension systolique doit être supérieure à la diastolique.")
    smoker = int(bool(inp.get("smoker")))
    cigs = float(inp.get("cigs_per_day") or 0)
    if cigs > 0 and not smoker:
        raise ValueError("Des cigarettes par jour sont indiquées alors que le patient n'est pas déclaré fumeur.")
    nan = float("nan")
    hr, glu = inp.get("heart_rate"), inp.get("glucose")
    heart = {
        "male": int(bool(inp["male"])), "age": age, "currentSmoker": smoker, "cigsPerDay": cigs if smoker else 0.0,
        "BPMeds": int(bool(inp.get("bp_meds"))), "prevalentStroke": int(bool(inp.get("stroke"))),
        "prevalentHyp": int(bool(inp.get("hypertension")) or sys_bp >= 140 or dia_bp >= 90),
        "diabetes": int(bool(inp.get("diabetes_known"))), "totChol": float(inp["tot_chol"]), "sysBP": sys_bp, "diaBP": dia_bp,
        "BMI": float(inp["bmi"]), "heartRate": float(hr) if hr not in (None, "") else nan,
        "glucose": float(glu) if glu not in (None, "") else nan,
    }
    diabetes = None
    if not inp.get("diabetes_known"):
        diabetes = {
            "HighBP": int(bool(inp.get("hypertension")) or bool(inp.get("bp_meds")) or sys_bp >= 140 or dia_bp >= 90),
            "HighChol": int(float(inp["tot_chol"]) >= 240), "BMI": float(inp["bmi"]), "Smoker": smoker,
            "PhysActivity": int(bool(inp.get("phys_activity"))), "HvyAlcoholConsump": int(bool(inp.get("heavy_alcohol"))),
            "Sex": int(bool(inp["male"])), "Age": age_band(age),
        }
    warnings = []
    if not 32 <= age <= 70:
        warnings.append("Le modèle cœur a été entraîné sur des patients de 32 à 70 ans : l'estimation est moins fiable hors de cette tranche.")
    if heart["BMI"] < 15 or heart["BMI"] > 55:
        warnings.append("IMC très inhabituel : vérifiez la taille et le poids saisis.")
    return {"heart": heart, "diabetes": diabetes, "warnings": warnings}

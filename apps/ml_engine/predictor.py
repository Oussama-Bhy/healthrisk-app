"""Prediction service. Everything in the app goes through `predict_risk`.

Contract for a trained model (what teammates drop in `artifacts/<disease>.joblib`):

    joblib.dump({"model": fitted_sklearn_estimator_with_predict_proba,
                 "feature_names": ["age", "bmi", ...]}, path)

If no artifact exists, a transparent heuristic is used so the whole app works
from day one. Replace it by training real models (see `train_baseline`).
"""
import math
from functools import lru_cache

import joblib
from django.conf import settings

from .features import DISEASES, defaults


class UnknownDisease(ValueError):
    pass


@lru_cache(maxsize=None)
def _load_artifact(disease):
    path = settings.ML_ARTIFACTS_DIR / f"{disease}.joblib"
    if path.exists():
        return joblib.load(path)
    return None


def clear_model_cache():
    _load_artifact.cache_clear()


def _clean_inputs(disease, values):
    """Coerce to float; missing values fall back to the reference default."""
    cleaned = {}
    for f in DISEASES[disease]["features"]:
        raw = values.get(f["name"], f["default"])
        try:
            cleaned[f["name"]] = float(raw)
        except (TypeError, ValueError):
            raise ValueError(f"Valeur invalide pour « {f['label']} » : {raw!r}")
    return cleaned


def _sigmoid(x):
    return 1 / (1 + math.exp(-x))


BIAS = -2.2  # heuristic: reference profile = about 10% risk


def _heuristic_proba(disease, inputs):
    z = BIAS
    for f in DISEASES[disease]["features"]:
        span = f["max"] - f["min"]
        z += f["weight"] * (inputs[f["name"]] - f["default"]) / span
    return _sigmoid(z)


def _model_proba(artifact, disease, inputs):
    import pandas as pd

    names = artifact["feature_names"]
    frame = pd.DataFrame([[inputs[n] for n in names]], columns=names)
    return float(artifact["model"].predict_proba(frame)[0][1])


def _proba(disease, inputs):
    artifact = _load_artifact(disease)
    if artifact is not None:
        return _model_proba(artifact, disease, inputs), "model"
    return _heuristic_proba(disease, inputs), "heuristic"


def risk_level(probability):
    t = settings.RISK_THRESHOLDS
    if probability >= t["high"]:
        return "high"
    if probability >= t["moderate"]:
        return "moderate"
    return "low"


def explain(disease, inputs, probability):
    """Contribution of each factor = risk(x) - risk(x with this factor at its reference value).

    Model-agnostic and dependency-free. Objective 9 / extension module can
    replace this by SHAP: keep the same return shape {feature: delta}.
    """
    contributions = {}
    ref = defaults(disease)
    for f in DISEASES[disease]["features"]:
        tweaked = dict(inputs)
        tweaked[f["name"]] = ref[f["name"]]
        p_ref, _ = _proba(disease, tweaked)
        contributions[f["name"]] = round(probability - p_ref, 4)
    return contributions


def predict_risk(disease, values):
    if disease not in DISEASES:
        raise UnknownDisease(disease)
    inputs = _clean_inputs(disease, values)
    probability, source = _proba(disease, inputs)
    artifact = _load_artifact(disease) if source == "model" else None
    model_info = None
    if artifact is not None and artifact.get("metrics"):
        m = artifact["metrics"]
        model_info = {
            "dataset": artifact.get("dataset"),
            "auc": round(m["roc_auc"]["mean"], 3) if "roc_auc" in m else None,
            "recall": round(m["recall"]["mean"], 3) if "recall" in m else None,
        }
    return {
        "disease": disease,
        "probability": round(probability, 4),
        "risk_level": risk_level(probability),
        "contributions": explain(disease, inputs, probability),
        "inputs": inputs,
        "source": source,  # "model" or "heuristic"
        "model_info": model_info,  # cross-validated quality of the trained model, if any
    }


def what_if(disease, values, changes):
    """Objective 9 helper: risk before/after changing some factors."""
    before = predict_risk(disease, values)
    after = predict_risk(disease, {**before["inputs"], **changes})
    return {"before": before["probability"], "after": after["probability"]}

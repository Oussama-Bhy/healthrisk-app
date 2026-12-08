"""Models, cross-validation, artifact and single prediction for objective 10 (no-show).

Pure scikit-learn (no Django import). Only scikit-learn models are used so that nothing extra has to be
installed: HistGradientBoosting plays the role of LightGBM/XGBoost.

Protocol shared with the team: seed 42 and the same 6 metrics (accuracy, precision, recall, F1, AUC,
AUPRC). Two differences, both on purpose:
  * folds are split BY PATIENT (StratifiedGroupKFold), because the same patient has several appointments;
  * precision / recall / F1 / accuracy are computed at a REMINDER BUDGET: the 20% of appointments with the
    highest score are flagged. This is how the tool is used (a clinic can only call so many patients),
    and it avoids the meaningless 0.5 cut-off on a 20% positive class. AUC and AUPRC need no cut-off.
"""
from __future__ import annotations

import os
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import (
    AdaBoostClassifier, ExtraTreesClassifier, GradientBoostingClassifier,
    HistGradientBoostingClassifier, RandomForestClassifier, StackingClassifier,
)
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, average_precision_score, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .data import FEATURES, FEATURE_LABELS, WEEKDAYS

SEED = 42
BUDGET = 0.20          # share of appointments that can receive a phone call
METRICS = ["accuracy", "precision", "recall", "f1", "roc_auc", "auprc"]
ARTIFACT_NAME = "no_show.joblib"

# apps/objectives/obj10_no_show/modeling.py -> parents[2] is apps/
ARTIFACT_DIR = Path(__file__).resolve().parents[2] / "ml_engine" / "artifacts"
RESULTS_PATH = Path(__file__).resolve().parent / "results" / "comparison.csv"


def make_models(seed: int = SEED, n_jobs: int = 2) -> dict:
    """name -> (family, estimator). Fresh instances every call."""
    rf = lambda: RandomForestClassifier(n_estimators=150, min_samples_leaf=30, n_jobs=n_jobs, random_state=seed)
    et = lambda: ExtraTreesClassifier(n_estimators=150, min_samples_leaf=30, n_jobs=n_jobs, random_state=seed)
    hgb = lambda: HistGradientBoostingClassifier(max_iter=400, learning_rate=0.03, max_leaf_nodes=31, min_samples_leaf=100,
                                                 l2_regularization=1.0, early_stopping=False, random_state=seed)
    return {
        "Régression logistique (référence)": ("référence", make_pipeline(StandardScaler(), LogisticRegression(max_iter=500))),
        "Random Forest": ("bagging", rf()),
        "Extra Trees": ("bagging", et()),
        "AdaBoost": ("boosting", AdaBoostClassifier(n_estimators=100, learning_rate=0.5, random_state=seed)),
        "Gradient Boosting": ("boosting", GradientBoostingClassifier(n_estimators=120, max_depth=3, subsample=0.8, random_state=seed)),
        "HistGradientBoosting": ("boosting", hgb()),
        "Stacking (RF + ET + HGB, méta-régression logistique)": ("stacking", StackingClassifier(
            estimators=[("rf", RandomForestClassifier(n_estimators=100, min_samples_leaf=30, n_jobs=n_jobs, random_state=seed)),
                        ("et", ExtraTreesClassifier(n_estimators=100, min_samples_leaf=30, n_jobs=n_jobs, random_state=seed)),
                        ("hgb", HistGradientBoostingClassifier(max_iter=250, learning_rate=0.05, max_leaf_nodes=31,
                                                               min_samples_leaf=100, l2_regularization=1.0, early_stopping=False, random_state=seed))],
            final_estimator=LogisticRegression(max_iter=500), cv=3, stack_method="predict_proba")),
    }


def budget_metrics(y_true, score, budget: float = BUDGET) -> dict:
    """The 6 team metrics. precision/recall/F1/accuracy flag the top `budget` share of scores."""
    y_true = np.asarray(y_true)
    score = np.asarray(score, dtype=float)
    # keep exactly the top k by rank (ties at the cut would otherwise flag more than the budget)
    k = int(round(budget * len(score)))
    order = np.argsort(-score, kind="mergesort")
    flag = np.zeros(len(score), dtype=bool)
    flag[order[:k]] = True
    base = y_true.mean()
    prec = precision_score(y_true, flag, zero_division=0)
    return {
        "accuracy": accuracy_score(y_true, flag),
        "precision": prec,
        "recall": recall_score(y_true, flag, zero_division=0),
        "f1": f1_score(y_true, flag, zero_division=0),
        "roc_auc": roc_auc_score(y_true, score),
        "auprc": average_precision_score(y_true, score),
        "lift": prec / base if base > 0 else float("nan"),
    }


def cross_validate(X, y, groups, models=None, n_splits: int = 5, seed: int = SEED, verbose: bool = True):
    """Grouped stratified CV. Returns (results DataFrame, out-of-fold scores dict name -> array)."""
    models = models if models is not None else make_models(seed)
    splitter = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    folds = list(splitter.split(X, y, groups))
    rows, oof = [], {}
    for name, (family, est) in models.items():
        t0 = time.time()
        per_fold, scores = [], np.full(len(y), np.nan)
        for tr, te in folds:
            est.fit(X.iloc[tr], y.iloc[tr])
            s = est.predict_proba(X.iloc[te])[:, 1]
            scores[te] = s
            per_fold.append(budget_metrics(y.iloc[te], s))
        frame = pd.DataFrame(per_fold)
        row = {"model": name, "family": family, "seconds": round(time.time() - t0, 1)}
        for m in METRICS + ["lift"]:
            row[f"{m}_mean"] = round(float(frame[m].mean()), 4)
            row[f"{m}_std"] = round(float(frame[m].std(ddof=1)), 4)
        rows.append(row)
        oof[name] = scores
        if verbose:
            print(f"{name:55s} AUC {row['roc_auc_mean']:.3f}±{row['roc_auc_std']:.3f}  AUPRC {row['auprc_mean']:.3f}  "
                  f"recall@{int(BUDGET*100)}% {row['recall_mean']:.3f}  lift {row['lift_mean']:.2f}  ({row['seconds']}s)", flush=True)
    return pd.DataFrame(rows), oof


def calibration_report(y, score, bins: int = 10) -> dict:
    """Brier score and expected calibration error of the out-of-fold scores."""
    y = np.asarray(y); score = np.asarray(score)
    brier = float(np.mean((score - y) ** 2))
    edges = np.quantile(score, np.linspace(0, 1, bins + 1))
    edges[-1] += 1e-9
    idx = np.clip(np.digitize(score, edges[1:-1]), 0, bins - 1)
    ece = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            ece += m.mean() * abs(score[m].mean() - y[m].mean())
    return {"brier": round(brier, 4), "ece": round(float(ece), 4)}


def make_artifact(model, model_name, X, y, oof_scores, info, results_row: dict) -> dict:
    """Everything the web page needs, in one picklable dict (same idea as the other modules)."""
    high = float(np.quantile(oof_scores, 1 - BUDGET))
    moderate = float(np.quantile(oof_scores, 0.50))
    baseline = {}
    for f in FEATURES:
        col = X[f]
        baseline[f] = float(col.mode().iloc[0]) if f in {"appt_weekday"} else float(col.median())
    return {
        "model": model, "feature_names": list(FEATURES), "model_name": model_name,
        "thresholds": {"high": high, "moderate": moderate}, "budget": BUDGET,
        "base_rate": float(np.mean(y)), "baseline_row": baseline,
        "calibration": calibration_report(y, oof_scores),
        "metrics": {k: results_row[k] for k in results_row if k.endswith("_mean") or k.endswith("_std")},
        "dataset": info.get("dataset"), "rows": int(len(y)), "patients": info.get("patients"),
        "seed": SEED,
    }


def artifact_path() -> Path:
    """Where the trained model lives. NO_SHOW_ARTIFACT overrides it (used by the tests)."""
    return Path(os.environ.get("NO_SHOW_ARTIFACT") or (ARTIFACT_DIR / ARTIFACT_NAME))


def save_artifact(artifact: dict, path=None) -> Path:
    path = Path(path) if path else artifact_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, path)
    return path


def load_artifact(path=None):
    """Return the artifact dict, or None if no model has been trained yet."""
    path = Path(path) if path else artifact_path()
    if not path.exists():
        return None
    return joblib.load(path)


def level_for(score: float, thresholds: dict) -> str:
    if score >= thresholds["high"]:
        return "high"
    if score >= thresholds["moderate"]:
        return "moderate"
    return "low"


def _score(artifact, row: dict) -> float:
    frame = pd.DataFrame([[row[f] for f in artifact["feature_names"]]], columns=artifact["feature_names"])
    return float(artifact["model"].predict_proba(frame)[0, 1])


def describe_value(feature: str, value: float) -> str:
    v = int(round(value))
    if feature == "lead_days":
        return "rendez-vous le jour même" if v == 0 else f"délai de {v} jour{'s' if v > 1 else ''}"
    if feature == "age":
        return f"{v} ans"
    if feature == "appt_weekday":
        return f"rendez-vous le {WEEKDAYS[min(max(v, 0), 6)]}"
    if feature in ("hypertension", "diabetes", "alcoholism", "handicap"):
        return FEATURE_LABELS[feature] + (" : oui" if v else " : non")
    if feature == "prev_appts":
        return f"{v} rendez-vous précédent{'s' if v > 1 else ''}"
    if feature == "book_hour":
        return f"réservé à {v} h"
    if feature == "pending_other":
        return f"{v} autre{'s' if v > 1 else ''} rendez-vous déjà réservé{'s' if v > 1 else ''}"
    if feature == "prev_noshows":
        return f"{v} rendez-vous manqué{'s' if v > 1 else ''}"
    return f"{FEATURE_LABELS.get(feature, feature)} : {v}"


def explain(artifact, row: dict, top: int = 3) -> list:
    """Which inputs push this score up or down? Each input is replaced by the typical value and the
    change of score is measured (model-agnostic, no SHAP needed). Returns the `top` largest effects."""
    base = _score(artifact, row)
    effects = []
    for f in artifact["feature_names"]:
        if row[f] == artifact["baseline_row"][f]:
            continue
        alt = dict(row); alt[f] = artifact["baseline_row"][f]
        delta = base - _score(artifact, alt)
        effects.append({"feature": f, "text": describe_value(f, row[f]), "points": round(delta * 100, 1)})
    effects.sort(key=lambda e: -abs(e["points"]))
    return [e for e in effects if abs(e["points"]) >= 0.5][:top]


def predict_one(artifact, row: dict) -> dict:
    s = _score(artifact, row)
    return {
        "score": s, "percent": round(s * 100), "level": level_for(s, artifact["thresholds"]),
        "factors": explain(artifact, row),
        "base_rate_percent": round(artifact["base_rate"] * 100),
    }

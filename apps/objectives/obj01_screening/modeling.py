"""Models, evaluation, artifact and single prediction for objective 1 (early screening). No Django import.

Protocol shared with the team: seed 42 and the same 6 metrics (accuracy, precision, recall, F1, AUC, AUPRC).
Choices specific to screening, on purpose:
  * the operating point is a RECALL TARGET (80%): the highest score threshold that still catches 80% of the
    people who will develop the disease, found on out-of-fold scores of the development set;
  * a test set (20%) is kept untouched until the end; model comparison uses 5-fold CV on the other 80%;
  * every model is probability-calibrated (sigmoid/isotonic) so that "23 %" means about 23 people out of 100;
  * the deployed model is the stacking (RF + HGB + LR, logistic meta-learner) as the objective states, and the
    comparison table says honestly whether a simpler model does as well;
  * a "clinical reference" (few classic variables, logistic regression) shows what the extra variables bring.
"""
from __future__ import annotations

import os
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier, StackingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, average_precision_score, f1_score, precision_recall_curve, precision_score,
                             recall_score, roc_auc_score)
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .data import FEATURE_LABELS, KINDS, AGE_BANDS

SEED = 42
RECALL_TARGET = 0.80
METRICS = ["accuracy", "precision", "recall", "f1", "roc_auc", "auprc"]
STACKING = "Stacking (RF + HGB + LR, méta-régression logistique)"
REFERENCE = "Référence clinique (régression logistique, variables classiques)"
RESULTS_DIR = Path(__file__).resolve().parent / "results"
ARTIFACT_DIR = Path(__file__).resolve().parents[2] / "ml_engine" / "artifacts"


# ---------------------------------------------------------------- models
def _lr(C=1.0):
    return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(C=C, max_iter=2000))


def _rf(n_jobs, seed, leaf):
    return make_pipeline(SimpleImputer(strategy="median"),
                         RandomForestClassifier(n_estimators=200, min_samples_leaf=leaf, n_jobs=n_jobs, random_state=seed))


def _hgb(seed, leaf):
    # HistGradientBoosting handles missing values natively
    return HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=leaf,
                                          l2_regularization=1.0, early_stopping=False, random_state=seed)


def calibrated(estimator, n_rows: int):
    method = "isotonic" if n_rows > 5000 else "sigmoid"
    return CalibratedClassifierCV(estimator, method=method, cv=3)


def make_models(kind: str, n_rows: int, seed: int = SEED, n_jobs: int = 2) -> dict:
    """name -> (family, estimator, columns or None). Fresh instances, all calibrated. `columns` restricts the inputs."""
    leaf = 20 if n_rows < 20000 else 60
    stack = StackingClassifier(
        estimators=[("rf", _rf(n_jobs, seed, leaf)), ("hgb", _hgb(seed, leaf)), ("lr", _lr())],
        final_estimator=LogisticRegression(max_iter=1000), cv=3, stack_method="predict_proba")
    return {
        "Régression logistique": ("simple", calibrated(_lr(), n_rows), None),
        "Random Forest": ("bagging", calibrated(_rf(n_jobs, seed, leaf), n_rows), None),
        "Gradient Boosting (HGB)": ("boosting", calibrated(_hgb(seed, leaf), n_rows), None),
        STACKING: ("stacking", calibrated(stack, n_rows), None),
        REFERENCE: ("référence", calibrated(_lr(), n_rows), KINDS[kind]["reference"]),
    }


# ---------------------------------------------------------------- metrics
def threshold_for_recall(y_true, score, target: float = RECALL_TARGET) -> float:
    """Highest threshold whose recall is at least `target` (on the given scores)."""
    _, rec, thr = precision_recall_curve(y_true, score)
    ok = rec[:-1] >= target
    return float(thr[ok].max()) if ok.any() else float(np.min(score))


def metrics_at(y_true, score, threshold: float) -> dict:
    y_true = np.asarray(y_true); score = np.asarray(score, dtype=float)
    flag = score >= threshold
    base = y_true.mean()
    prec = precision_score(y_true, flag, zero_division=0)
    return {
        "accuracy": accuracy_score(y_true, flag), "precision": prec, "recall": recall_score(y_true, flag, zero_division=0),
        "f1": f1_score(y_true, flag, zero_division=0), "roc_auc": roc_auc_score(y_true, score),
        "auprc": average_precision_score(y_true, score), "flagged_share": float(flag.mean()),
        "lift": prec / base if base > 0 else float("nan"),
    }


def calibration_report(y, score, bins: int = 10) -> dict:
    y = np.asarray(y); score = np.asarray(score)
    brier = float(np.mean((score - y) ** 2))
    edges = np.quantile(score, np.linspace(0, 1, bins + 1)); edges[-1] += 1e-9
    idx = np.clip(np.digitize(score, edges[1:-1]), 0, bins - 1)
    ece = sum(float((idx == b).mean()) * abs(score[idx == b].mean() - y[idx == b].mean()) for b in range(bins) if (idx == b).any())
    return {"brier": round(brier, 4), "ece": round(float(ece), 4)}


def _cols(X, columns):
    return X if columns is None else X[columns]


def evaluate(kind: str, X, y, n_splits: int = 5, seed: int = SEED, n_jobs: int = 2, verbose: bool = True) -> dict:
    """Split 80/20, 5-fold CV on the 80%, threshold at the recall target from out-of-fold scores, final check on the
    20% test set. Returns everything the report and the artifact need."""
    X_dev, X_te, y_dev, y_te = train_test_split(X, y, test_size=0.2, stratify=y, random_state=seed)
    X_dev, X_te = X_dev.reset_index(drop=True), X_te.reset_index(drop=True)
    y_dev, y_te = y_dev.reset_index(drop=True), y_te.reset_index(drop=True)
    folds = list(StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=seed).split(X_dev, y_dev))
    rows, oof, test_scores, thresholds = [], {}, {}, {}
    for name, (family, _, columns) in make_models(kind, len(X_dev), seed, n_jobs).items():
        t0 = time.time()
        scores = np.full(len(y_dev), np.nan)
        for tr, te in folds:
            est = make_models(kind, len(tr), seed, n_jobs)[name][1]
            est.fit(_cols(X_dev, columns).iloc[tr], y_dev.iloc[tr])
            scores[te] = est.predict_proba(_cols(X_dev, columns).iloc[te])[:, 1]
        thr = threshold_for_recall(y_dev, scores)
        per_fold = pd.DataFrame([metrics_at(y_dev.iloc[te], scores[te], thr) for _, te in folds])
        final = make_models(kind, len(X_dev), seed, n_jobs)[name][1].fit(_cols(X_dev, columns), y_dev)
        ts = final.predict_proba(_cols(X_te, columns))[:, 1]
        tm = metrics_at(y_te, ts, thr)
        row = {"model": name, "family": family, "threshold": round(thr, 4), "seconds": round(time.time() - t0, 1)}
        for m in METRICS + ["lift", "flagged_share"]:
            row[f"{m}_mean"] = round(float(per_fold[m].mean()), 4)
            row[f"{m}_std"] = round(float(per_fold[m].std(ddof=1)), 4)
        for m in METRICS + ["lift"]:
            row[f"test_{m}"] = round(float(tm[m]), 4)
        row.update({f"cal_{k}": v for k, v in calibration_report(y_dev, scores).items()})
        rows.append(row); oof[name] = scores; test_scores[name] = ts; thresholds[name] = thr
        if verbose:
            print(f"{name:58s} AUC {row['roc_auc_mean']:.3f}±{row['roc_auc_std']:.3f}  AUPRC {row['auprc_mean']:.3f}  "
                  f"recall {row['recall_mean']:.2f}  precision {row['precision_mean']:.3f}  test AUC {row['test_roc_auc']:.3f} ({row['seconds']}s)", flush=True)
    return {"results": pd.DataFrame(rows), "oof": oof, "test_scores": test_scores, "thresholds": thresholds,
            "X_dev": X_dev, "y_dev": y_dev, "X_test": X_te, "y_test": y_te}


def bootstrap_ci(y_true, score, threshold: float, n: int = 300, seed: int = SEED) -> dict:
    """95% percentile intervals of AUC, recall and precision on the test set."""
    rng = np.random.default_rng(seed)
    y_true = np.asarray(y_true); score = np.asarray(score)
    out = {"roc_auc": [], "recall": [], "precision": []}
    for _ in range(n):
        idx = rng.integers(0, len(y_true), len(y_true))
        if y_true[idx].min() == y_true[idx].max():
            continue
        m = metrics_at(y_true[idx], score[idx], threshold)
        for k in out:
            out[k].append(m[k])
    return {k: [round(float(np.percentile(v, 2.5)), 3), round(float(np.percentile(v, 97.5)), 3)] for k, v in out.items()}


def subgroup_table(kind: str, X_test, y_test, score, threshold: float) -> pd.DataFrame:
    """Recall / precision by sex and age group on the test set (does the tool miss some patients?)."""
    age_col = KINDS[kind]["age_column"]
    sex_col = "male" if kind == "heart" else "Sex"
    age = X_test[age_col]
    if kind == "diabetes":   # band code -> rough years
        age = age.map(lambda b: 18 + 5 * (b - 1) if b > 1 else 21)
    groups = {"Âge < 45": age < 45, "Âge 45-55": (age >= 45) & (age <= 55), "Âge > 55": age > 55,
              "Femmes": X_test[sex_col] == 0, "Hommes": X_test[sex_col] == 1}
    rows = []
    y_test = np.asarray(y_test); score = np.asarray(score)
    for label, mask in groups.items():
        m = np.asarray(mask)
        if m.sum() < 20 or y_test[m].sum() == 0:
            continue
        flag = score[m] >= threshold
        rows.append({"group": label, "n": int(m.sum()), "positives": int(y_test[m].sum()), "prevalence": round(float(y_test[m].mean()), 3),
                     "flagged_share": round(float(flag.mean()), 3),
                     "recall": round(float(recall_score(y_test[m], flag, zero_division=0)), 3),
                     "precision": round(float(precision_score(y_test[m], flag, zero_division=0)), 3)})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- artifact
def make_artifact(kind, model, model_name, X, y, calibration, threshold, info, row: dict, ci: dict, subgroups) -> dict:
    baseline = {f: float(X[f].median()) for f in X.columns}
    return {
        "kind": kind, "model": model, "model_name": model_name, "feature_names": list(X.columns), "threshold": float(threshold),
        "recall_target": RECALL_TARGET, "base_rate": float(np.mean(y)), "baseline_row": baseline,
        "calibration": calibration,
        "metrics": {k: v for k, v in row.items() if k.endswith("_mean") or k.endswith("_std") or k.startswith("test_")},
        "test_ci": ci, "subgroups": subgroups.to_dict("records") if subgroups is not None else [],
        "dataset": info.get("dataset"), "rows": int(info.get("rows", len(y))), "seed": SEED,
    }


def artifact_path(kind: str) -> Path:
    base = Path(os.environ.get("SCREENING_ARTIFACT_DIR") or ARTIFACT_DIR)
    return base / f"screening_{kind}.joblib"


def save_artifact(kind: str, artifact: dict, path=None) -> Path:
    path = Path(path) if path else artifact_path(kind)
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, path)
    return path


def load_artifact(kind: str, path=None):
    path = Path(path) if path else artifact_path(kind)
    return joblib.load(path) if path.exists() else None


# ---------------------------------------------------------------- one prediction
MODERATE_SHARE = 0.75   # "to watch" = at least 3/4 of the screening threshold (the threshold itself sits below the average risk)


def level_for(score: float, artifact: dict) -> str:
    if score >= artifact["threshold"]:
        return "high"
    if score >= MODERATE_SHARE * artifact["threshold"]:
        return "moderate"
    return "low"


def _score(artifact, row: dict) -> float:
    frame = pd.DataFrame([[row[f] for f in artifact["feature_names"]]], columns=artifact["feature_names"])
    return float(artifact["model"].predict_proba(frame)[0, 1])


def describe_value(feature: str, value: float) -> str:
    v = value
    if feature in ("age",):
        return f"{int(round(v))} ans"
    if feature == "Age":
        return f"tranche d'âge {AGE_BANDS[int(min(max(v, 1), 13)) - 1]} ans"
    if feature in ("sysBP", "diaBP"):
        return f"{FEATURE_LABELS[feature].lower()} {int(round(v))} mmHg"
    if feature in ("totChol", "glucose"):
        return f"{FEATURE_LABELS[feature].lower()} {int(round(v))} mg/dL"
    if feature == "BMI":
        return f"IMC {v:.1f}"
    if feature == "heartRate":
        return f"fréquence cardiaque {int(round(v))}/min"
    if feature == "cigsPerDay":
        return f"{int(round(v))} cigarettes par jour"
    if feature == "PhysActivity":
        return "activité physique régulière" if v else "pas d'activité physique régulière"
    if feature in ("male", "Sex"):
        return "homme" if v else "femme"
    return FEATURE_LABELS.get(feature, feature) + (" : oui" if v else " : non")


def explain(artifact, row: dict, top: int = 4) -> list:
    """Replace each input by the typical (median) value and measure the score change. Model-agnostic, no SHAP.
    Positive points push the risk up."""
    base = _score(artifact, row)
    effects = []
    for f in artifact["feature_names"]:
        v = row[f]
        if v is None or (isinstance(v, float) and np.isnan(v)) or v == artifact["baseline_row"][f]:
            continue
        alt = dict(row); alt[f] = artifact["baseline_row"][f]
        delta = base - _score(artifact, alt)
        effects.append({"feature": f, "text": describe_value(f, v), "points": round(delta * 100, 1)})
    effects.sort(key=lambda e: -abs(e["points"]))
    return [e for e in effects if abs(e["points"]) >= 0.3][:top]


def predict_one(artifact, row: dict) -> dict:
    s = _score(artifact, row)
    return {"score": s, "percent": round(s * 100, 1), "level": level_for(s, artifact), "flagged": s >= artifact["threshold"],
            "factors": explain(artifact, row), "base_rate_percent": round(artifact["base_rate"] * 100, 1)}

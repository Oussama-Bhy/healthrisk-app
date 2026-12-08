"""Training pipeline for objective 1. Pure Python (no Django): the management command only calls this."""
from __future__ import annotations

import json

from . import data, modeling


def run_training(kind: str, csv_path=None, n_splits=5, max_rows=60000, artifact_path=None, results_dir=None,
                 pick=None, n_jobs=2, verbose=True):
    """Load -> split -> CV on all models -> test check + CI + subgroups -> save CSV/JSON -> refit on all data -> artifact.

    The deployed model is the stacking (objective statement). `pick` overrides it with another model name."""
    X, y, info = data.load_kind(kind, csv_path, max_rows=max_rows)
    if verbose:
        print(json.dumps(info, ensure_ascii=False))
    ev = modeling.evaluate(kind, X, y, n_splits=n_splits, n_jobs=n_jobs, verbose=verbose)
    results = ev["results"].sort_values("auprc_mean", ascending=False).reset_index(drop=True)
    name = pick or modeling.STACKING
    if name not in set(results["model"]):
        raise ValueError(f"Modèle inconnu : {name}")
    row = results[results["model"] == name].iloc[0].to_dict()
    thr = ev["thresholds"][name]
    ci = modeling.bootstrap_ci(ev["y_test"], ev["test_scores"][name], thr)
    sub = modeling.subgroup_table(kind, ev["X_test"], ev["y_test"], ev["test_scores"][name], thr)

    out_dir = results_dir or modeling.RESULTS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    results.to_csv(out_dir / f"comparison_{kind}.csv", index=False)
    sub.to_csv(out_dir / f"subgroups_{kind}.csv", index=False)
    deployable = results[results["family"] != "référence"]
    best = deployable.iloc[0]
    limit = best["auprc_mean"] - best["auprc_std"]
    simplest = next(r for _, r in deployable.sort_values("seconds").iterrows() if r["auprc_mean"] >= limit)
    ref = results[results["family"] == "référence"].iloc[0]
    summary = {"kind": kind, "info": info, "deployed": name, "threshold": thr, "recall_target": modeling.RECALL_TARGET,
               "best_by_auprc": best["model"], "simplest_within_1std": simplest["model"], "test_ci": ci,
               "delta_auc_vs_reference": round(float(row["roc_auc_mean"] - ref["roc_auc_mean"]), 4),
               "delta_auprc_vs_reference": round(float(row["auprc_mean"] - ref["auprc_mean"]), 4)}
    (out_dir / f"summary_{kind}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    # final model: same pipeline refit on ALL the rows, same threshold
    cols = modeling.make_models(kind, len(X))[name][2]
    model = modeling.make_models(kind, len(X))[name][1]
    Xf = X if cols is None else X[cols]
    model.fit(Xf, y)
    cal = modeling.calibration_report(ev["y_dev"], ev["oof"][name])
    artifact = modeling.make_artifact(kind, model, name, Xf, y, cal, thr, info, row, ci, sub)
    out = modeling.save_artifact(kind, artifact, artifact_path)
    return {"results": results, "subgroups": sub, "summary": summary, "artifact": out}

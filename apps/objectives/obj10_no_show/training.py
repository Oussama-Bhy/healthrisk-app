"""Training pipeline for objective 10. Pure Python (no Django): the management command only calls this."""
from __future__ import annotations

import json

from . import data, modeling


def run_training(csv_path=None, n_splits=5, artifact_path=None, results_path=None, pick=None, verbose=True):
    """Load -> clean -> grouped CV on all models -> save results CSV -> refit the best model -> save artifact.

    The deployed model is the one with the best mean AUPRC (override with `pick`)."""
    X, y, groups, info = data.build_dataset(csv_path)
    if verbose:
        print(json.dumps({k: v for k, v in info.items() if k != "features"}, ensure_ascii=False))
    results, oof = modeling.cross_validate(X, y, groups, n_splits=n_splits, verbose=verbose)
    results = results.sort_values("auprc_mean", ascending=False).reset_index(drop=True)
    path = results_path or modeling.RESULTS_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    results.to_csv(path, index=False)
    best_name = pick or results.iloc[0]["model"]
    row = results[results["model"] == best_name].iloc[0].to_dict()
    model = modeling.make_models()[best_name][1]
    model.fit(X, y)
    artifact = modeling.make_artifact(model, best_name, X, y, oof[best_name], info, row)
    out = modeling.save_artifact(artifact, artifact_path)
    return {"results": results, "best": best_name, "artifact": out, "info": info, "calibration": artifact["calibration"]}

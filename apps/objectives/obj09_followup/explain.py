"""Exact baseline Shapley values for the small objective-9 tabular models.

The reference vector is the app's configured default profile. This is an
interventional single-reference explanation, not a causal effect.
"""
from math import factorial
import pandas as pd
from apps.ml_engine.features import DISEASES, defaults
from apps.ml_engine.predictor import _load_artifact, _heuristic_proba


def explain_shapley(disease, inputs):
    features = DISEASES[disease]['features']
    names = [f['name'] for f in features]
    n = len(names)
    reference = defaults(disease)
    rows = [[inputs[name] if mask & (1 << i) else reference[name] for i, name in enumerate(names)] for mask in range(1 << n)]
    artifact = _load_artifact(disease)
    if artifact is not None:
        frame = pd.DataFrame(rows, columns=names)[artifact['feature_names']]
        scores = artifact['model'].predict_proba(frame)[:, 1]
    else:
        scores = [_heuristic_proba(disease, dict(zip(names, row))) for row in rows]
    result = {}
    for i, name in enumerate(names):
        contribution = 0.0
        for mask in range(1 << n):
            if mask & (1 << i):
                continue
            size = mask.bit_count()
            weight = factorial(size) * factorial(n-size-1) / factorial(n)
            contribution += weight * (scores[mask | (1 << i)] - scores[mask])
        result[name] = round(float(contribution), 6)
    return result

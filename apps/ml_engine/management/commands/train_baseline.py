"""Train a stacking model for one disease on its article dataset and save it.

    python manage.py download_data
    python manage.py train_baseline --disease diabetes
    python manage.py train_baseline --disease heart --csv data/D1_heart_comprehensive.csv

Evaluation: repeated stratified K-fold CV (default 5 folds x 5 repeats) with the 6
metrics of the article, reported as mean +/- std. Imputation and scaling live INSIDE
the pipeline, so they are refit in every fold (no data leakage). Exact duplicate rows
are dropped first, otherwise copies of one patient land in train and test.

This is a STARTING POINT: the modelling modules (bagging, boosting, stacking) replace
the model with their own and the nested-CV protocol from the fiche.
"""
from datetime import datetime, timezone

import joblib
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier, StackingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import RepeatedStratifiedKFold, cross_validate
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from apps.ml_engine.datasets import DATASETS, load_dataset
from apps.ml_engine.features import feature_names
from apps.ml_engine.predictor import clear_model_cache

SCORING = {  # the 6 metrics of the article
    "accuracy": "accuracy", "precision": "precision", "recall": "recall",
    "f1": "f1", "roc_auc": "roc_auc", "auprc": "average_precision",
}


def build_model(seed):
    return make_pipeline(
        SimpleImputer(strategy="median"),
        StandardScaler(),
        StackingClassifier(
            estimators=[
                ("rf", RandomForestClassifier(n_estimators=150, random_state=seed, n_jobs=-1)),
                ("gb", GradientBoostingClassifier(random_state=seed)),
                ("lr", LogisticRegression(max_iter=1000)),
            ],
            final_estimator=LogisticRegression(max_iter=1000),
            stack_method="predict_proba",
            cv=5,
        ),
    )


class Command(BaseCommand):
    help = "Train a baseline stacking classifier on the article dataset and save it to ml_engine/artifacts/"

    def add_arguments(self, parser):
        parser.add_argument("--disease", required=True, choices=list(DATASETS))
        parser.add_argument("--csv", help="Override the default file data/<dataset>.csv")
        parser.add_argument("--folds", type=int, default=5)
        parser.add_argument("--repeats", type=int, default=5)
        parser.add_argument("--seed", type=int, default=42)
        parser.add_argument("--keep-duplicates", action="store_true")

    def handle(self, *args, **opts):
        disease, seed = opts["disease"], opts["seed"]
        try:
            X, y, info = load_dataset(disease, opts["csv"], drop_duplicates=not opts["keep_duplicates"])
        except (FileNotFoundError, ValueError) as exc:
            raise CommandError(str(exc))

        self.stdout.write(f"Dataset {info['article_id']} ({info['file']}): {info['rows_raw']} rows, "
                          f"{info['duplicates_dropped']} duplicates dropped, {info['rows_used']} used, "
                          f"positive rate {info['positive_rate']}")
        if info["missing_per_column"]:
            self.stdout.write(f"Missing values (imputed by median inside each fold): {info['missing_per_column']}")

        cv = RepeatedStratifiedKFold(n_splits=opts["folds"], n_repeats=opts["repeats"], random_state=seed)
        self.stdout.write(f"Evaluating with {opts['folds']}x{opts['repeats']} stratified CV ...")
        res = cross_validate(build_model(seed), X, y, cv=cv, scoring=SCORING, n_jobs=-1)
        metrics = {k: {"mean": float(res[f"test_{k}"].mean()), "std": float(res[f"test_{k}"].std())} for k in SCORING}
        for k, v in metrics.items():
            self.stdout.write(f"  {k:10s} {v['mean']:.3f} +/- {v['std']:.3f}")

        model = build_model(seed).fit(X, y)
        settings.ML_ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
        path = settings.ML_ARTIFACTS_DIR / f"{disease}.joblib"
        joblib.dump({
            "model": model, "feature_names": feature_names(disease), "metrics": metrics,
            "dataset": info["article_id"], "data_info": info, "seed": seed,
            "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }, path)
        clear_model_cache()
        self.stdout.write(self.style.SUCCESS(f"Saved {path}"))

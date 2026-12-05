"""Train a stacking model for one disease from a CSV and save it where the app loads it.

Example:
    python manage.py train_baseline --disease diabetes --csv data/diabetes.csv \
        --target Outcome --rename Glucose=glucose BMI=bmi Age=age BloodPressure=blood_pressure

The CSV columns must be renamed to the names in apps/ml_engine/features.py.
Missing feature columns are filled with the reference default.
This is a STARTING POINT: the modelling modules (bagging, boosting, stacking)
will replace it with the real nested-CV protocol.
"""
import joblib
import pandas as pd
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from sklearn.ensemble import RandomForestClassifier, StackingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from apps.ml_engine.features import DISEASES, defaults, feature_names
from apps.ml_engine.predictor import clear_model_cache


class Command(BaseCommand):
    help = "Train a baseline stacking classifier and save it to ml_engine/artifacts/"

    def add_arguments(self, parser):
        parser.add_argument("--disease", required=True, choices=list(DISEASES))
        parser.add_argument("--csv", required=True)
        parser.add_argument("--target", required=True, help="0/1 target column")
        parser.add_argument("--rename", nargs="*", default=[], help="OLD=new column renames")
        parser.add_argument("--seed", type=int, default=42)

    def handle(self, *args, **opts):
        disease = opts["disease"]
        df = pd.read_csv(opts["csv"])
        df = df.rename(columns=dict(r.split("=", 1) for r in opts["rename"]))
        if opts["target"] not in df.columns:
            raise CommandError(f"Target column {opts['target']!r} not found. Columns: {list(df.columns)}")

        names = feature_names(disease)
        ref = defaults(disease)
        for n in names:
            if n not in df.columns:
                self.stdout.write(self.style.WARNING(f"Column {n!r} missing, filled with default {ref[n]}"))
                df[n] = ref[n]
        X, y = df[names], df[opts["target"]]

        seed = opts["seed"]
        model = make_pipeline(
            StandardScaler(),
            StackingClassifier(
                estimators=[
                    ("rf", RandomForestClassifier(n_estimators=200, random_state=seed)),
                    ("lr", LogisticRegression(max_iter=1000)),
                ],
                final_estimator=LogisticRegression(max_iter=1000),
                stack_method="predict_proba",
                cv=5,
            ),
        )
        scores = cross_val_score(model, X, y, cv=5, scoring="roc_auc")
        self.stdout.write(f"5-fold AUC: {scores.mean():.3f} +/- {scores.std():.3f}")
        model.fit(X, y)

        settings.ML_ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
        path = settings.ML_ARTIFACTS_DIR / f"{disease}.joblib"
        joblib.dump({"model": model, "feature_names": names}, path)
        clear_model_cache()
        self.stdout.write(self.style.SUCCESS(f"Saved {path}"))

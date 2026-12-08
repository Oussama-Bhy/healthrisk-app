"""Django-free tests for data.py, modeling.py and training.py (they also run with plain `python -m unittest`)."""
import json
import math
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from . import data, modeling, training


def synthetic_framingham(n=700, seed=0):
    rng = np.random.default_rng(seed)
    age = rng.integers(33, 70, n)
    sys_bp = rng.normal(130, 18, n).round()
    male = rng.integers(0, 2, n)
    smoker = rng.integers(0, 2, n)
    z = -7 + 0.07 * age + 0.015 * sys_bp + 0.5 * male + 0.4 * smoker
    y = (rng.random(n) < 1 / (1 + np.exp(-z))).astype(int)
    df = pd.DataFrame({"male": male, "age": age, "education": 2, "currentSmoker": smoker, "cigsPerDay": smoker * 10.0,
                       "BPMeds": 0, "prevalentStroke": 0, "prevalentHyp": (sys_bp > 140).astype(int), "diabetes": 0,
                       "totChol": rng.normal(235, 40, n).round(), "sysBP": sys_bp, "diaBP": (sys_bp * 0.62).round(),
                       "BMI": rng.normal(26, 4, n).round(1), "heartRate": rng.normal(76, 11, n).round(), "glucose": rng.normal(82, 15, n).round(),
                       "TenYearCHD": y})
    df.loc[rng.choice(n, 40, replace=False), "glucose"] = np.nan
    return df


def synthetic_cdc(n=1500, seed=0, rate_shift=-2.4):
    rng = np.random.default_rng(seed)
    d = pd.DataFrame({"HighBP": rng.integers(0, 2, n), "HighChol": rng.integers(0, 2, n), "BMI": rng.normal(28, 6, n).clip(14, 70).round(),
                      "Smoker": rng.integers(0, 2, n), "PhysActivity": rng.integers(0, 2, n), "HvyAlcoholConsump": (rng.random(n) < 0.05).astype(int),
                      "Sex": rng.integers(0, 2, n), "Age": rng.integers(1, 14, n)})
    z = rate_shift + 0.9 * d["HighBP"] + 0.05 * (d["BMI"] - 28) + 0.15 * d["Age"] - 0.4 * d["PhysActivity"]
    d["Diabetes_binary"] = (rng.random(n) < 1 / (1 + np.exp(-z))).astype(float)
    return d


class AgeBandTests(unittest.TestCase):
    def test_bands_follow_the_cdc_coding(self):
        self.assertEqual([data.age_band(a) for a in (18, 24, 25, 29, 30, 52, 79, 80, 95)], [1, 1, 2, 2, 3, 7, 12, 13, 13])


class LoaderTests(unittest.TestCase):
    def test_framingham_loader_drops_duplicates_and_keeps_nan(self):
        df = synthetic_framingham(200)
        df = pd.concat([df, df.iloc[:5]])
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "framingham.csv"; df.to_csv(p, index=False)
            X, y, info = data.load_framingham(p)
        self.assertEqual(len(X), 200)
        self.assertEqual(info["duplicates_dropped"], 5)
        self.assertEqual(list(X.columns), data.HEART_FEATURES)
        self.assertTrue(X["glucose"].isna().any())

    def test_missing_file_gives_a_clear_message(self):
        with self.assertRaises(FileNotFoundError):
            data.load_framingham(Path(tempfile.gettempdir()) / "does_not_exist_framingham.csv")
        with self.assertRaises(FileNotFoundError):
            data.load_cdc(Path(tempfile.gettempdir()) / "does_not_exist_cdc.csv")

    def test_balanced_cdc_file_is_refused(self):
        df = synthetic_cdc(1000, rate_shift=0.0)   # ~50% positive
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "balanced.csv"; df.to_csv(p, index=False)
            with self.assertRaisesRegex(ValueError, "équilibré"):
                data.load_cdc(p)

    def test_cdc_loader_subsamples_and_keeps_only_early_features(self):
        df = synthetic_cdc(1500); df["GenHlth"] = 3; df["Income"] = 5   # columns that must never reach the model
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "cdc.csv"; df.to_csv(p, index=False)
            X, y, info = data.load_cdc(p, max_rows=500)
        self.assertEqual(len(X), 500)
        self.assertTrue(info["subsampled"])
        self.assertEqual(list(X.columns), data.DIABETES_FEATURES)
        for banned in ("GenHlth", "Income", "Education", "HeartDiseaseorAttack", "Stroke", "glucose"):
            self.assertNotIn(banned, X.columns)


class InputTests(unittest.TestCase):
    BASE = dict(age=52, male=False, smoker=True, cigs_per_day=10, bp_meds=False, stroke=False, hypertension=False,
                diabetes_known=False, tot_chol=250, sys_bp=145, dia_bp=92, bmi=29.0, heart_rate=None, glucose=None,
                phys_activity=False, heavy_alcohol=False)

    def test_rows_have_exactly_the_model_columns(self):
        built = data.build_rows(self.BASE)
        self.assertEqual(list(built["heart"].keys()), data.HEART_FEATURES)
        self.assertEqual(list(built["diabetes"].keys()), data.DIABETES_FEATURES)
        self.assertEqual(built["diabetes"]["Age"], 7)
        self.assertEqual(built["diabetes"]["HighBP"], 1)       # 145/92 counts as high blood pressure
        self.assertEqual(built["diabetes"]["HighChol"], 1)     # >= 240 mg/dL
        self.assertTrue(math.isnan(built["heart"]["glucose"]))

    def test_known_diabetes_skips_diabetes_screening(self):
        built = data.build_rows({**self.BASE, "diabetes_known": True})
        self.assertIsNone(built["diabetes"])
        self.assertEqual(built["heart"]["diabetes"], 1)

    def test_impossible_inputs_are_refused(self):
        for bad in ({"age": 12}, {"sys_bp": 80, "dia_bp": 90}, {"smoker": False, "cigs_per_day": 5}):
            with self.assertRaises(ValueError):
                data.build_rows({**self.BASE, **bad})

    def test_age_outside_training_range_gives_a_warning(self):
        self.assertTrue(data.build_rows({**self.BASE, "age": 80})["warnings"])
        self.assertFalse(data.build_rows(self.BASE)["warnings"])

    def test_bmi(self):
        self.assertEqual(data.bmi_from(170, 72.25), 25.0)


class MetricTests(unittest.TestCase):
    def test_threshold_reaches_the_recall_target(self):
        rng = np.random.default_rng(1)
        y = (rng.random(2000) < 0.15).astype(int)
        s = np.clip(y * 0.25 + rng.random(2000) * 0.75, 0, 1)
        thr = modeling.threshold_for_recall(y, s, 0.8)
        m = modeling.metrics_at(y, s, thr)
        self.assertGreaterEqual(m["recall"], 0.8)
        self.assertLess(m["recall"], 0.86)
        for k in modeling.METRICS:
            self.assertIn(k, m)

    def test_bootstrap_interval_contains_the_estimate(self):
        rng = np.random.default_rng(2)
        y = (rng.random(800) < 0.2).astype(int)
        s = np.clip(y * 0.3 + rng.random(800) * 0.7, 0, 1)
        thr = modeling.threshold_for_recall(y, s, 0.8)
        ci = modeling.bootstrap_ci(y, s, thr, n=100)
        auc = modeling.metrics_at(y, s, thr)["roc_auc"]
        self.assertLessEqual(ci["roc_auc"][0], auc); self.assertGreaterEqual(ci["roc_auc"][1], auc)

    def test_subgroups_skip_tiny_groups(self):
        X = pd.DataFrame({"age": [30] * 100 + [60] * 5, "male": [0, 1] * 52 + [1]})
        y = pd.Series([0, 1] * 52 + [1]); s = np.random.default_rng(0).random(105)
        tab = modeling.subgroup_table("heart", X, y, s, 0.5)
        self.assertNotIn("Âge > 55", set(tab["group"]))
        self.assertIn("Âge < 45", set(tab["group"]))


class LevelTests(unittest.TestCase):
    def test_three_levels_around_the_screening_threshold(self):
        art = {"threshold": 0.10, "base_rate": 0.15}   # threshold below the average risk, as in the real models
        self.assertEqual(modeling.level_for(0.10, art), "high")
        self.assertEqual(modeling.level_for(0.30, art), "high")
        self.assertEqual(modeling.level_for(0.08, art), "moderate")
        self.assertEqual(modeling.level_for(0.0749, art), "low")


class TrainingTests(unittest.TestCase):
    def _train(self, kind, df, name, **kw):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        csv = Path(tmp.name) / name; df.to_csv(csv, index=False)
        return training.run_training(kind, csv_path=csv, n_splits=2, artifact_path=Path(tmp.name) / "m.joblib",
                                     results_dir=Path(tmp.name) / "res", n_jobs=1, verbose=False, **kw), Path(tmp.name)

    def test_heart_training_end_to_end(self):
        out, tmp = self._train("heart", synthetic_framingham(500), "framingham.csv")
        s = out["summary"]
        self.assertEqual(s["deployed"], modeling.STACKING)
        self.assertEqual(set(out["results"]["model"]), {"Régression logistique", "Random Forest", "Gradient Boosting (HGB)", modeling.STACKING, modeling.REFERENCE})
        for m in modeling.METRICS:
            self.assertIn(f"{m}_mean", out["results"].columns)
        art = modeling.load_artifact("heart", out["artifact"])
        self.assertEqual(art["feature_names"], data.HEART_FEATURES)
        self.assertTrue((tmp / "res" / "comparison_heart.csv").exists())
        json.loads((tmp / "res" / "summary_heart.json").read_text(encoding="utf-8"))
        # the deployed model works on a row with missing optional values and explains itself
        row = data.build_rows(InputTests.BASE)["heart"]
        res = modeling.predict_one(art, row)
        self.assertTrue(0 <= res["percent"] <= 100)
        self.assertIn(res["level"], {"low", "moderate", "high"})
        self.assertIsInstance(res["factors"], list)

    def test_riskier_profile_scores_higher(self):
        out, _ = self._train("heart", synthetic_framingham(700, seed=3), "framingham.csv")
        art = modeling.load_artifact("heart", out["artifact"])
        low = data.build_rows({**InputTests.BASE, "age": 35, "smoker": False, "cigs_per_day": 0, "sys_bp": 110, "dia_bp": 70, "male": False})["heart"]
        high = data.build_rows({**InputTests.BASE, "age": 66, "male": True, "sys_bp": 165, "dia_bp": 95})["heart"]
        self.assertGreater(modeling.predict_one(art, high)["score"], modeling.predict_one(art, low)["score"])

    def test_diabetes_training_end_to_end(self):
        out, _ = self._train("diabetes", synthetic_cdc(900), "cdc.csv", max_rows=None)
        art = modeling.load_artifact("diabetes", out["artifact"])
        self.assertEqual(art["feature_names"], data.DIABETES_FEATURES)
        row = data.build_rows(InputTests.BASE)["diabetes"]
        self.assertTrue(0 <= modeling.predict_one(art, row)["percent"] <= 100)

    def test_unknown_model_name_is_refused(self):
        with self.assertRaises(ValueError):
            self._train("heart", synthetic_framingham(300), "framingham.csv", pick="Réseau de neurones")

    def test_missing_artifact_returns_none(self):
        self.assertIsNone(modeling.load_artifact("heart", Path(tempfile.gettempdir()) / "nope_screening.joblib"))


if __name__ == "__main__":
    unittest.main()

import json

from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.patients.models import Consultation

from .predictor import UnknownDisease, predict_risk, risk_level, what_if
from .testing import HeuristicOnlyMixin


class PredictorTests(HeuristicOnlyMixin, TestCase):
    def test_reference_profile_is_low_risk(self):
        self.assertEqual(predict_risk("diabetes", {})["risk_level"], "low")

    def test_bad_profile_is_high_risk(self):
        r = predict_risk("diabetes", {"glucose": 250, "bmi": 42, "age": 65})
        self.assertEqual(r["risk_level"], "high")
        self.assertGreater(r["contributions"]["glucose"], 0)

    def test_unknown_disease(self):
        with self.assertRaises(UnknownDisease):
            predict_risk("flu", {})

    def test_invalid_value(self):
        with self.assertRaises(ValueError):
            predict_risk("diabetes", {"bmi": "abc"})

    def test_what_if_lower_bmi_lowers_risk(self):
        r = what_if("diabetes", {"bmi": 32, "glucose": 140}, {"bmi": 26})
        self.assertLess(r["after"], r["before"])

    def test_thresholds(self):
        self.assertEqual(risk_level(0.1), "low")
        self.assertEqual(risk_level(0.3), "moderate")
        self.assertEqual(risk_level(0.8), "high")


class ApiAndFormTests(HeuristicOnlyMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.patient_user = User.objects.create_user("pat", password="pass12345!", role="patient")
        self.client.login(username="pat", password="pass12345!")

    def test_api_requires_login(self):
        self.client.logout()
        r = self.client.post(reverse("predict_api", args=["diabetes"]), "{}", content_type="application/json")
        self.assertEqual(r.status_code, 302)

    def test_api_ok(self):
        r = self.client.post(reverse("predict_api", args=["heart"]), json.dumps({"age": 60}), content_type="application/json")
        self.assertEqual(r.status_code, 200)
        self.assertIn("probability", r.json())

    def test_api_unknown_disease(self):
        r = self.client.post(reverse("predict_api", args=["flu"]), "{}", content_type="application/json")
        self.assertEqual(r.status_code, 404)

    def test_form_saves_consultation_for_patient(self):
        r = self.client.post(reverse("predict_form", args=["diabetes"]), {"glucose": "180", "bmi": "30"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Consultation.objects.filter(patient__user=self.patient_user).count(), 1)

    def test_form_shows_error_on_bad_input(self):
        r = self.client.post(reverse("predict_form", args=["diabetes"]), {"bmi": "abc"})
        self.assertContains(r, "Valeur invalide")


import tempfile
from pathlib import Path

from django.core.management import call_command
from django.test import override_settings

from .datasets import load_dataset
from .predictor import clear_model_cache

HEART_COLS = ["age", "sex", "chest pain type", "resting bp s", "cholesterol", "fasting blood sugar",
              "resting ecg", "max heart rate", "exercise angina", "oldpeak", "ST slope", "target"]


def _write_heart_csv(path, n=160):
    import numpy as np
    rng = np.random.default_rng(1)
    rows = []
    for i in range(n):
        age = int(rng.integers(30, 75)); bp = int(rng.integers(100, 180)); chol = int(rng.integers(150, 320))
        mhr = int(rng.integers(90, 190)); ang = int(rng.integers(0, 2))
        target = int(age / 75 + ang + (180 - mhr) / 90 + rng.normal(0, .4) > 1.6)
        rows.append([age, int(rng.integers(0, 2)), int(rng.integers(1, 5)), bp, chol, int(rng.integers(0, 2)),
                     int(rng.integers(0, 3)), mhr, ang, round(float(rng.uniform(0, 3)), 1), int(rng.integers(0, 4)), target])
    rows.append(rows[0])               # an exact duplicate, must be dropped
    rows[1][4] = 0                     # D1 stores missing cholesterol as 0
    rows[2][3] = 0                     # and missing blood pressure
    import csv
    with open(path, "w", newline="") as f:
        w = csv.writer(f); w.writerow(HEART_COLS); w.writerows(rows)


class DatasetLoaderTests(TestCase):
    def test_heart_columns_map_zero_missing_and_duplicates(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "h.csv"; _write_heart_csv(p)
            X, y, info = load_dataset("heart", p)
        self.assertEqual(list(X.columns)[:3], ["age", "sex", "chest_pain_type"])
        self.assertEqual(info["duplicates_dropped"], 1)
        self.assertEqual(info["missing_per_column"], {"resting_bp": 1, "cholesterol": 1})

    def test_missing_column_gives_helpful_error(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.csv"; p.write_text("foo,bar,outcome\n1,2,0\n3,4,1\n")
            with self.assertRaises(ValueError) as ctx:
                load_dataset("diabetes", p)
        self.assertIn("Columns in file", str(ctx.exception))

    def test_headerless_pima_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "pima.csv"
            p.write_text("6,148,72,35,0,33.6,0.627,50,1\n1,85,66,29,0,26.6,0.351,31,0\n")
            X, y, info = load_dataset("diabetes", p)
        self.assertEqual(len(X), 2)
        self.assertEqual(int(X.loc[0, "glucose"]), 148)
        self.assertTrue(X["insulin"].isna().all())  # the 0 insulin values are "not measured"


class TrainCommandTest(TestCase):
    def test_train_then_predict_uses_the_model(self):
        with tempfile.TemporaryDirectory() as art, tempfile.TemporaryDirectory() as d:
            p = Path(d) / "h.csv"; _write_heart_csv(p, n=200)
            with override_settings(ML_ARTIFACTS_DIR=Path(art)):
                clear_model_cache()
                call_command("train_baseline", disease="heart", csv=str(p), folds=3, repeats=1, verbosity=0)
                r = predict_risk("heart", {"age": 70, "max_heart_rate": 100, "exercise_angina": 1})
                self.assertEqual(r["source"], "model")
                self.assertIn("auc", r["model_info"])
                clear_model_cache()
        clear_model_cache()


class D8CodingTests(TestCase):
    COLS = ("Age,Gender,Polyuria,Polydipsia,sudden weight loss,weakness,Polyphagia,Genital thrush,"
            "visual blurring,Itching,Irritability,delayed healing,partial paresis,muscle stiffness,"
            "Alopecia,Obesity,class")

    def test_yes_no_text_is_converted(self):
        row_pos = "40,Male," + ",".join(["Yes"] * 14) + ",Positive"
        row_neg = "30,Female," + ",".join(["No"] * 14) + ",Negative"
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "d8.csv"; p.write_text("\n".join([self.COLS, row_pos, row_neg]) + "\n")
            X, y, info = load_dataset("diabetes_symptoms", p)
        self.assertEqual(list(y), [1, 0])
        self.assertEqual(int(X.loc[0, "polyuria"]), 1)
        self.assertEqual(int(X.loc[1, "polyuria"]), 0)
        self.assertEqual(X.shape[1], 14)

    def test_symptoms_model_ignores_age_and_sex(self):
        # D8 sampling artifact: 88% of unique female rows are positive. See features.py.
        from .features import feature_names
        names = feature_names("diabetes_symptoms")
        self.assertNotIn("age", names)
        self.assertNotIn("gender", names)

    def test_duplicates_are_judged_on_the_full_row(self):
        # Same symptoms but different age = two different people, NOT duplicates.
        # An exact copy of a full row IS a duplicate.
        sym = ",".join(["No"] * 14)
        rows = [f"40,Male,{sym},Negative", f"60,Male,{sym},Negative", f"40,Male,{sym},Negative"]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "d8.csv"; p.write_text("\n".join([self.COLS] + rows) + "\n")
            X, y, info = load_dataset("diabetes_symptoms", p)
        self.assertEqual(info["duplicates_dropped"], 1)
        self.assertEqual(len(X), 2)

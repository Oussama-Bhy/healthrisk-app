"""Django-free tests for data.py and modeling.py (they also run with plain `python -m unittest`)."""
import tempfile
import unittest
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from . import data, modeling


def raw_frame(rows):
    """rows: (patient, scheduled 'YYYY-MM-DD', appointment 'YYYY-MM-DD', age, no_show 'Yes'/'No')."""
    return pd.DataFrame({
        "PatientId": [r[0] for r in rows], "AppointmentID": range(len(rows)), "Gender": "F",
        "ScheduledDay": [r[1] + "T08:00:00Z" for r in rows], "AppointmentDay": [r[2] + "T00:00:00Z" for r in rows],
        "Age": [r[3] for r in rows], "Neighbourhood": "X", "Scholarship": 0, "Hipertension": 0, "Diabetes": 0,
        "Alcoholism": 0, "Handcap": 0, "SMS_received": 0, "No-show": [r[4] for r in rows],
    })


class CleaningTests(unittest.TestCase):
    def test_bad_rows_are_removed_and_counted(self):
        raw = raw_frame([
            (1, "2016-05-02", "2016-05-04", 30, "No"),
            (2, "2016-05-05", "2016-05-03", 40, "No"),   # appointment before booking
            (3, "2016-05-02", "2016-05-04", -1, "No"),   # negative age
            (4, "2016-05-02", "2016-05-04", 150, "Yes"),  # impossible age
        ])
        df, rep = data.clean(raw)
        self.assertEqual(len(df), 1)
        self.assertEqual(rep["dropped_appointment_before_booking"], 1)
        self.assertEqual(rep["dropped_invalid_age"], 2)

    def test_target_and_lead_days(self):
        raw = raw_frame([(1, "2016-05-02", "2016-05-09", 30, "Yes"), (2, "2016-05-02", "2016-05-02", 30, "No")])
        df, _ = data.clean(raw)
        self.assertEqual(list(df[data.TARGET]), [1, 0])
        self.assertEqual(list(df["lead_days"]), [7, 0])

    def test_handicap_levels_become_yes_no(self):
        raw = raw_frame([(1, "2016-05-02", "2016-05-03", 30, "No")])
        raw["Handcap"] = 3
        df, _ = data.clean(raw)
        self.assertEqual(df["handicap"].iloc[0], 1)

    def test_forbidden_columns_never_reach_the_model(self):
        for banned in ("Neighbourhood", "Scholarship", "Gender", "SMS_received"):
            self.assertNotIn(banned.lower(), data.FEATURES)
        self.assertEqual(len(data.FEATURES), len(set(data.FEATURES)))


class HistoryTests(unittest.TestCase):
    def test_history_uses_only_past_appointments(self):
        raw = raw_frame([
            (7, "2016-05-02", "2016-05-04", 30, "Yes"),   # first visit
            (7, "2016-05-10", "2016-05-12", 30, "No"),    # booked after the first one took place
            (7, "2016-05-03", "2016-05-20", 30, "No"),    # booked BEFORE the first one took place
        ])
        df, _ = data.clean(raw)
        df = data.add_history(df)
        by_appt = df.set_index("appt_date")
        self.assertEqual(by_appt.loc["2016-05-04", "prev_appts"], 0)
        self.assertEqual((by_appt.loc["2016-05-12", "prev_appts"], by_appt.loc["2016-05-12", "prev_noshows"]), (1, 1))
        # the third was booked on 05-03: the 05-04 visit had not happened yet, so no history
        self.assertEqual(by_appt.loc["2016-05-20", "prev_appts"], 0)

    def test_history_never_counts_the_row_itself(self):
        raw = raw_frame([(1, "2016-05-02", "2016-05-04", 30, "Yes")])
        df = data.add_history(data.clean(raw)[0])
        self.assertEqual(df["prev_appts"].iloc[0], 0)


class PendingTests(unittest.TestCase):
    def test_pending_counts_only_earlier_bookings_still_to_come(self):
        raw = raw_frame([
            (9, "2016-05-02", "2016-05-20", 30, "No"),   # A: booked first, visit on 05-20
            (9, "2016-05-05", "2016-05-25", 30, "No"),   # B: booked later, visit on 05-25
        ])
        raw["ScheduledDay"] = ["2016-05-02T08:00:00Z", "2016-05-05T10:00:00Z"]
        df = data.add_history(data.clean(raw)[0]).set_index("appt_date")
        self.assertEqual(df.loc["2016-05-20", "pending_other"], 0)   # B did not exist yet
        self.assertEqual(df.loc["2016-05-25", "pending_other"], 1)   # A was already booked and still to come

    def test_booking_hour_is_kept(self):
        raw = raw_frame([(1, "2016-05-02", "2016-05-04", 30, "No")])
        raw["ScheduledDay"] = "2016-05-02T15:30:00Z"
        self.assertEqual(data.clean(raw)[0]["book_hour"].iloc[0], 15)


class InputTests(unittest.TestCase):
    def test_row_from_inputs(self):
        row = data.row_from_inputs(40, date(2026, 12, 7), date(2026, 12, 14), hypertension=True, prev_appts=3, prev_noshows=1)
        self.assertEqual(row["lead_days"], 7.0)
        self.assertEqual(row["appt_weekday"], 0.0)  # a Monday
        self.assertEqual(row["hypertension"], 1.0)
        self.assertEqual(list(row), data.FEATURES)

    def test_impossible_inputs_are_rejected(self):
        with self.assertRaises(ValueError):
            data.row_from_inputs(40, date(2026, 12, 7), date(2026, 12, 1))
        with self.assertRaises(ValueError):
            data.row_from_inputs(40, date(2026, 12, 7), date(2026, 12, 8), prev_appts=1, prev_noshows=2)
        with self.assertRaises(ValueError):
            data.row_from_inputs(40, date(2026, 12, 7), date(2026, 12, 8), booking_hour=25)

    def test_missing_csv_gives_a_helpful_error(self):
        with self.assertRaises(FileNotFoundError) as ctx:
            data.load_raw("/nonexistent/file.csv")
        self.assertIn("Kaggle", str(ctx.exception))


def synthetic(n=1500, seed=42):
    """Small dataset where a long lead time and past no-shows raise the risk."""
    rng = np.random.default_rng(seed)
    X = pd.DataFrame({
        "age": rng.integers(0, 90, n), "lead_days": rng.integers(0, 60, n), "appt_weekday": rng.integers(0, 6, n),
        "hypertension": rng.integers(0, 2, n), "diabetes": rng.integers(0, 2, n), "alcoholism": rng.integers(0, 2, n),
        "handicap": rng.integers(0, 2, n), "prev_appts": rng.integers(0, 6, n),
        "book_hour": rng.integers(7, 19, n), "pending_other": rng.integers(0, 3, n),
    }).astype(float)
    X["prev_noshows"] = np.minimum(rng.integers(0, 3, n), X["prev_appts"]).astype(float)
    p = 0.08 + 0.006 * X["lead_days"] + 0.12 * X["prev_noshows"] - 0.001 * X["age"]
    y = pd.Series((rng.random(n) < p.clip(0.02, 0.9)).astype(int))
    groups = pd.Series(rng.integers(0, n // 2, n))
    return X[data.FEATURES], y, groups


class ModelingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.X, cls.y, cls.groups = synthetic()
        models = {"RF": ("bagging", modeling.make_models()["Random Forest"][1])}
        cls.results, cls.oof = modeling.cross_validate(cls.X, cls.y, cls.groups, models=models, n_splits=3, verbose=False)
        model = modeling.make_models()["Random Forest"][1].fit(cls.X, cls.y)
        row = cls.results.iloc[0].to_dict()
        cls.artifact = modeling.make_artifact(model, "Random Forest", cls.X, cls.y, cls.oof["RF"], {"dataset": "synthetic", "patients": 1}, row)

    def test_budget_metrics_flag_exactly_the_budget(self):
        y = np.array([1] * 20 + [0] * 80)
        perfect = modeling.budget_metrics(y, y.astype(float) + np.linspace(0, 0.01, 100))
        self.assertAlmostEqual(perfect["recall"], 1.0)
        self.assertAlmostEqual(perfect["precision"], 1.0)
        self.assertAlmostEqual(perfect["roc_auc"], 1.0)
        self.assertAlmostEqual(perfect["lift"], 5.0)

    def test_random_scores_have_lift_near_one(self):
        rng = np.random.default_rng(0)
        y = (rng.random(20000) < 0.2).astype(int)
        m = modeling.budget_metrics(y, rng.random(20000))
        self.assertAlmostEqual(m["lift"], 1.0, delta=0.1)
        self.assertAlmostEqual(m["roc_auc"], 0.5, delta=0.02)

    def test_all_team_metrics_reported(self):
        for m in modeling.METRICS:
            self.assertIn(f"{m}_mean", self.results.columns)
            self.assertIn(f"{m}_std", self.results.columns)

    def test_cv_is_reproducible_with_seed_42(self):
        models = {"RF": ("bagging", modeling.make_models()["Random Forest"][1])}
        again, _ = modeling.cross_validate(self.X, self.y, self.groups, models=models, n_splits=3, verbose=False)
        self.assertEqual(self.results["roc_auc_mean"].iloc[0], again["roc_auc_mean"].iloc[0])

    def test_model_learns_the_signal(self):
        self.assertGreater(self.results["roc_auc_mean"].iloc[0], 0.62)

    def test_levels_and_prediction(self):
        art = self.artifact
        risky = data.row_from_inputs(25, date(2026, 1, 1), date(2026, 2, 28), prev_appts=4, prev_noshows=2)
        safe = data.row_from_inputs(80, date(2026, 1, 1), date(2026, 1, 1))
        r_risky, r_safe = modeling.predict_one(art, risky), modeling.predict_one(art, safe)
        self.assertGreater(r_risky["score"], r_safe["score"])
        self.assertIn(r_risky["level"], {"moderate", "high"})
        self.assertEqual(modeling.level_for(0.99, art["thresholds"]), "high")
        self.assertEqual(modeling.level_for(0.0, art["thresholds"]), "low")

    def test_explanation_names_the_real_driver(self):
        risky = data.row_from_inputs(40, date(2026, 1, 1), date(2026, 3, 1), prev_appts=4, prev_noshows=2)
        features = [f["feature"] for f in modeling.explain(self.artifact, risky)]
        self.assertTrue({"lead_days", "prev_noshows"} & set(features))

    def test_artifact_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = modeling.save_artifact(self.artifact, Path(tmp) / "m.joblib")
            loaded = modeling.load_artifact(path)
        self.assertEqual(loaded["feature_names"], data.FEATURES)
        self.assertIsNone(modeling.load_artifact("/nonexistent/m.joblib"))

    def test_models_cover_the_three_families(self):
        families = {fam for fam, _ in modeling.make_models().values()}
        self.assertTrue({"bagging", "boosting", "stacking"} <= families)


if __name__ == "__main__":
    unittest.main()

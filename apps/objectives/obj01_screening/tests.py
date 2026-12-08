import os
import tempfile
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from django.test import TestCase
from django.urls import reverse
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from apps.accounts.models import User

from . import data, modeling
from .models import ScreeningEvaluation
from .test_pipeline import synthetic_cdc, synthetic_framingham

VALID = {
    "reference": "A-102", "age": "52", "sex": "F", "height_cm": "165", "weight_kg": "79", "sys_bp": "145", "dia_bp": "92",
    "tot_chol": "250", "glucose": "", "heart_rate": "", "cigs_per_day": "10", "smoker": "on",
}


def tiny_artifact(kind):
    """A small, fast logistic model packaged like the real artifact (the tests do not need the stacking)."""
    df = synthetic_framingham(600) if kind == "heart" else synthetic_cdc(900)
    cols = data.HEART_FEATURES if kind == "heart" else data.DIABETES_FEATURES
    target = data.HEART_TARGET if kind == "heart" else data.DIABETES_TARGET
    X, y = df[cols].astype(float), (df[target] > 0).astype(int)
    model = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(max_iter=500)).fit(X, y)
    scores = model.predict_proba(X)[:, 1]
    thr = modeling.threshold_for_recall(y, scores)
    row = {"roc_auc_mean": 0.7, "auprc_mean": 0.3, "recall_mean": 0.8, "precision_mean": 0.2, "test_roc_auc": 0.7}
    return modeling.make_artifact(kind, model, "Test LR", X, y, modeling.calibration_report(y, scores), thr,
                                  {"dataset": "synthetic", "rows": len(y)}, row, {}, None)


class ScreeningViewTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._tmp = tempfile.TemporaryDirectory()
        for kind in ("heart", "diabetes"):
            modeling.save_artifact(kind, tiny_artifact(kind), Path(cls._tmp.name) / f"screening_{kind}.joblib")

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()
        super().tearDownClass()

    def setUp(self):
        patcher = mock.patch.dict(os.environ, {"SCREENING_ARTIFACT_DIR": self._tmp.name})
        patcher.start(); self.addCleanup(patcher.stop)
        self.doctor = User.objects.create_user("doc1", password="pass12345!", role="doctor")
        self.other = User.objects.create_user("doc2", password="pass12345!", role="doctor")
        self.patient = User.objects.create_user("pat", password="pass12345!")
        self.url = reverse("obj01_screening:index")

    def login(self, name="doc1"):
        self.client.login(username=name, password="pass12345!")

    def test_anonymous_is_redirected_and_patient_is_forbidden(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.login("pat")
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_doctor_sees_the_form_and_staff_too(self):
        self.login()
        self.assertEqual(self.client.get(self.url).status_code, 200)
        User.objects.create_user("boss", password="pass12345!", is_staff=True)
        self.client.logout(); self.login("boss")
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_valid_submission_saves_an_evaluation_for_this_doctor(self):
        self.login()
        response = self.client.post(self.url, VALID)
        ev = ScreeningEvaluation.objects.get()
        self.assertRedirects(response, reverse("obj01_screening:detail", args=[ev.pk]))
        self.assertEqual(ev.doctor, self.doctor)
        self.assertEqual(ev.reference, "A-102")
        self.assertIsNotNone(ev.heart_percent); self.assertIsNotNone(ev.diabetes_percent)
        self.assertIn(ev.heart_level, {"low", "moderate", "high"})
        self.assertIsNone(ev.inputs["glucose"])     # missing optional value stored as null, not NaN
        self.assertEqual(self.client.get(response.url).status_code, 200)

    def test_known_diabetes_has_no_diabetes_score(self):
        self.login()
        self.client.post(self.url, {**VALID, "diabetes_known": "on"})
        ev = ScreeningEvaluation.objects.get()
        self.assertIsNone(ev.diabetes_percent)
        self.assertIsNotNone(ev.heart_percent)

    def test_name_like_reference_and_impossible_values_are_refused(self):
        self.login()
        for bad in ({"reference": "Marie Dupont"}, {"sys_bp": "80", "dia_bp": "90"}, {"age": "10"}, {"cigs_per_day": "5", "smoker": ""}):
            response = self.client.post(self.url, {**VALID, **bad})
            self.assertEqual(response.status_code, 200)
        self.assertEqual(ScreeningEvaluation.objects.count(), 0)

    def test_a_doctor_cannot_open_or_delete_another_doctors_evaluation(self):
        self.login()
        self.client.post(self.url, VALID)
        ev = ScreeningEvaluation.objects.get()
        self.client.logout(); self.login("doc2")
        self.assertEqual(self.client.get(reverse("obj01_screening:detail", args=[ev.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("obj01_screening:delete", args=[ev.pk])).status_code, 404)
        self.assertEqual(ScreeningEvaluation.objects.count(), 1)

    def test_decision_and_follow_up_are_saved_and_past_dates_refused(self):
        self.login()
        self.client.post(self.url, VALID)
        ev = ScreeningEvaluation.objects.get()
        url = reverse("obj01_screening:detail", args=[ev.pk])
        past = (date.today() - timedelta(days=2)).isoformat()
        self.client.post(url, {"decision": "exams", "follow_up_date": past})
        ev.refresh_from_db(); self.assertEqual(ev.decision, "pending")
        future = (date.today() + timedelta(days=30)).isoformat()
        self.client.post(url, {"decision": "exams", "follow_up_date": future})
        ev.refresh_from_db()
        self.assertEqual(ev.decision, "exams"); self.assertEqual(ev.follow_up_date.isoformat(), future)

    def test_delete_removes_the_evaluation(self):
        self.login()
        self.client.post(self.url, VALID)
        ev = ScreeningEvaluation.objects.get()
        self.assertEqual(self.client.get(reverse("obj01_screening:delete", args=[ev.pk])).status_code, 405)   # POST only
        self.client.post(reverse("obj01_screening:delete", args=[ev.pk]))
        self.assertEqual(ScreeningEvaluation.objects.count(), 0)

    def test_page_without_trained_model_explains_what_to_do(self):
        self.login()
        with mock.patch.dict(os.environ, {"SCREENING_ARTIFACT_DIR": tempfile.gettempdir() + "/no_such_dir_screening"}):
            response = self.client.get(self.url)
            self.assertContains(response, "train_screening")
            self.client.post(self.url, VALID)
        self.assertEqual(ScreeningEvaluation.objects.count(), 0)

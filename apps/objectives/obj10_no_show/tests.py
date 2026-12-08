import os
import tempfile
from datetime import date, timedelta
from pathlib import Path

from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User

from . import data, modeling
from .test_pipeline import synthetic

URL = reverse("obj10_no_show:index")


def form_data(**override):
    today = date.today()
    base = {"age": "35", "scheduled_date": today.isoformat(), "appointment_date": (today + timedelta(days=30)).isoformat(),
            "prev_appts": "4", "prev_noshows": "2", "booking_hour": "10", "pending_other": "0"}
    base.update(override)
    return base


class Objective10SmokeTest(TestCase):
    def test_login_required(self):
        r = self.client.get(URL)
        self.assertEqual(r.status_code, 302)
        self.assertIn("login", r["Location"])


class NoModelTests(TestCase):
    """Before anyone has run train_no_show the page must still work and say so."""

    def setUp(self):
        self._old = os.environ.get("NO_SHOW_ARTIFACT")
        os.environ["NO_SHOW_ARTIFACT"] = "/nonexistent/no_show.joblib"
        self.client.force_login(User.objects.create_user("t", password="pass12345!"))

    def tearDown(self):
        os.environ.pop("NO_SHOW_ARTIFACT", None)
        if self._old is not None:
            os.environ["NO_SHOW_ARTIFACT"] = self._old

    def test_page_explains_how_to_train(self):
        r = self.client.get(URL)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "train_no_show")

    def test_post_without_model_does_not_crash(self):
        r = self.client.post(URL, form_data())
        self.assertEqual(r.status_code, 200)
        self.assertNotContains(r, "Action conseillée")


class PredictionScreenTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        X, y, groups = synthetic()
        models = {"Random Forest": ("bagging", modeling.make_models()["Random Forest"][1])}
        results, oof = modeling.cross_validate(X, y, groups, models=models, n_splits=3, verbose=False)
        model = modeling.make_models()["Random Forest"][1].fit(X, y)
        art = modeling.make_artifact(model, "Random Forest", X, y, oof["Random Forest"], {"dataset": "synthetic", "patients": 1}, results.iloc[0].to_dict())
        cls._tmp = tempfile.TemporaryDirectory()
        cls._path = str(Path(cls._tmp.name) / "no_show.joblib")
        modeling.save_artifact(art, cls._path)
        cls._old = os.environ.get("NO_SHOW_ARTIFACT")
        os.environ["NO_SHOW_ARTIFACT"] = cls._path

    @classmethod
    def tearDownClass(cls):
        os.environ.pop("NO_SHOW_ARTIFACT", None)
        if cls._old is not None:
            os.environ["NO_SHOW_ARTIFACT"] = cls._old
        cls._tmp.cleanup()
        super().tearDownClass()

    def setUp(self):
        self.client.force_login(User.objects.create_user("t", password="pass12345!"))

    def test_form_is_shown_with_disclaimer_and_no_patient_identity_field(self):
        r = self.client.get(URL)
        self.assertContains(r, "jamais à refuser")
        self.assertNotContains(r, 'name="name"')
        self.assertNotContains(r, 'name="patient')
        self.assertNotContains(r, "neighbourhood")

    def test_booking_date_defaults_to_today(self):
        r = self.client.get(URL)
        self.assertContains(r, f'value="{date.today().isoformat()}"')

    def test_valid_post_gives_level_and_action(self):
        r = self.client.post(URL, form_data())
        self.assertContains(r, "Action conseillée")
        self.assertContains(r, "Probabilité estimée d'absence")
        self.assertIn(r.context["result"]["level"], {"low", "moderate", "high"})

    def test_riskier_profile_scores_higher(self):
        today = date.today()
        risky = self.client.post(URL, form_data()).context["result"]["score"]
        safe = self.client.post(URL, form_data(appointment_date=today.isoformat(), prev_appts="0", prev_noshows="0", age="70")).context["result"]["score"]
        self.assertGreater(risky, safe)

    def test_appointment_before_booking_is_rejected(self):
        r = self.client.post(URL, form_data(appointment_date=(date.today() - timedelta(days=3)).isoformat()))
        self.assertContains(r, "avant la date de prise de rendez-vous")
        self.assertNotIn("result", r.context)

    def test_more_noshows_than_appointments_is_rejected(self):
        r = self.client.post(URL, form_data(prev_appts="1", prev_noshows="3"))
        self.assertContains(r, "dépasse")

    def test_out_of_range_age_is_rejected(self):
        r = self.client.post(URL, form_data(age="150"))
        self.assertNotIn("result", r.context)

    def test_missing_field_is_rejected(self):
        d = form_data(); del d["age"]
        r = self.client.post(URL, d)
        self.assertNotIn("result", r.context)

    def test_nothing_is_stored(self):
        from apps.patients.models import Consultation
        before = Consultation.objects.count()
        self.client.post(URL, form_data())
        self.assertEqual(Consultation.objects.count(), before)

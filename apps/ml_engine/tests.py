import json

from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.patients.models import Consultation

from .predictor import UnknownDisease, predict_risk, risk_level, what_if


class PredictorTests(TestCase):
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


class ApiAndFormTests(TestCase):
    def setUp(self):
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

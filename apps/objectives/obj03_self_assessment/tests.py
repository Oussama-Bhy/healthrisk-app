from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.ml_engine.features import DISEASES
from apps.ml_engine.testing import HeuristicOnlyMixin
from apps.patients.models import Consultation

URL = reverse("obj03_self_assessment:index")
SYMPTOMS = [f["name"] for f in DISEASES["diabetes_symptoms"]["features"] if f.get("choices") and f["name"] != "gender"]


def answers(**yes):
    """Complete valid form: everything 'No' except the symptoms given as yes."""
    data = {"age": "45", "gender": "0"}
    data.update({s: "0" for s in SYMPTOMS})
    data.update({k: "1" for k in yes})
    return data


class QuestionnaireTests(HeuristicOnlyMixin, TestCase):
    def test_public_page_shows_form_and_disclaimer(self):
        r = self.client.get(URL)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "ne pose pas de diagnostic")
        self.assertContains(r, 'type="radio"', count=2 * len(SYMPTOMS))
        self.assertContains(r, "Vos réponses ne sont pas enregistrées")

    def test_no_symptoms_is_low_risk(self):
        r = self.client.post(URL, answers())
        self.assertContains(r, "Risque faible")

    def test_classic_symptoms_are_high_risk(self):
        r = self.client.post(URL, answers(polyuria=1, polydipsia=1, sudden_weight_loss=1))
        self.assertContains(r, "Risque élevé")
        self.assertContains(r, "Soif intense")

    def test_missing_answer_is_rejected(self):
        data = answers(); del data["polyuria"]
        r = self.client.post(URL, data)
        self.assertContains(r, "répondre à toutes les questions")
        self.assertNotIn("result", r.context)

    def test_invalid_age_is_rejected(self):
        data = answers(); data["age"] = "250"
        self.assertContains(self.client.post(URL, data), "doit être entre")

    def test_answers_are_kept_after_submit(self):
        r = self.client.post(URL, answers(polyuria=1))
        self.assertContains(r, "checked", count=len(SYMPTOMS))

    def test_anonymous_result_is_not_stored(self):
        self.client.post(URL, answers(polyuria=1))
        self.assertEqual(Consultation.objects.count(), 0)


class SaveToHistoryTests(HeuristicOnlyMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user("pat", password="pass12345!", role="patient")
        self.client.login(username="pat", password="pass12345!")

    def test_checkbox_offered_to_patients(self):
        self.assertContains(self.client.get(URL), 'name="save"')

    def test_not_saved_without_consent(self):
        self.client.post(URL, answers(polyuria=1))
        self.assertEqual(Consultation.objects.count(), 0)

    def test_saved_when_patient_ticks_box(self):
        data = answers(polyuria=1, polydipsia=1); data["save"] = "1"
        self.client.post(URL, data)
        c = Consultation.objects.get()
        self.assertEqual((c.patient.user, c.disease), (self.user, "diabetes_symptoms"))

    def test_doctor_is_not_offered_the_checkbox(self):
        User.objects.create_user("doc", password="pass12345!", role="doctor")
        self.client.login(username="doc", password="pass12345!")
        self.assertNotContains(self.client.get(URL), 'name="save"')

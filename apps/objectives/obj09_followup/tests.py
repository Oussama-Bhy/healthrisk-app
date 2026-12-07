from unittest.mock import patch
from django.test import TestCase
from django.urls import reverse
from apps.accounts.models import User
from apps.ml_engine.features import DISEASES
from apps.patients.models import Consultation
from .models import Reminder, Review

class FollowupTests(TestCase):
    def setUp(self):
        self.patient_user = User.objects.create_user('patient', password='pass12345!')
        self.other = User.objects.create_user('other', password='pass12345!')
        self.doctor = User.objects.create_user('doctor', password='pass12345!', role='doctor')
        self.patient = self.patient_user.patient_profile
        self.patient.doctors.add(self.doctor)
        self.client.force_login(self.doctor)

    def test_doctor_creates_and_reviews_consultation(self):
        data = {f['name']: f['default'] for f in DISEASES['diabetes']['features']}
        with patch('apps.objectives.obj09_followup.views.predict_risk') as predict, patch('apps.objectives.obj09_followup.views.explain_shapley', return_value={'bmi': .1}):
            predict.return_value = {'inputs': data, 'probability': .4, 'risk_level': 'moderate', 'contributions': {'bmi': .1}, 'source': 'model', 'model_info': {'dataset': 'D9'}}
            response = self.client.post(reverse('obj09_followup:measurement', args=[self.patient.pk, 'diabetes']), data)
        self.assertEqual(response.status_code, 302)
        c = Consultation.objects.get(patient=self.patient)
        self.assertEqual(self.client.post(reverse('obj09_followup:detail', args=[self.patient.pk, c.pk]), {'advice': 'Discutez avec votre médecin.'}).status_code, 302)
        self.assertTrue(Review.objects.filter(consultation=c, reviewed_by=self.doctor).exists())
        self.client.force_login(self.patient_user)
        self.assertContains(self.client.get(reverse('obj09_followup:detail', args=[self.patient.pk, c.pk])), 'Discutez avec votre médecin.')
        self.assertEqual(self.client.post(reverse('obj09_followup:detail', args=[self.patient.pk, c.pk]), {'advice': 'non'}).status_code, 404)

    def test_unrelated_user_cannot_access_or_add_reminders(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse('obj09_followup:patient', args=[self.patient.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('obj09_followup:add_reminder', args=[self.patient.pk]), {'title': 'test', 'due_at': '2027-01-01T12:00'}).status_code, 404)
        self.assertFalse(Reminder.objects.exists())

    def test_measurement_rejects_missing_or_invalid_data(self):
        response = self.client.post(reverse('obj09_followup:measurement', args=[self.patient.pk, 'diabetes']), {'glucose': '999'})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Consultation.objects.exists())

    def test_simulation_rejects_nonmodifiable_factor(self):
        c = Consultation.objects.create(patient=self.patient, disease='diabetes', inputs={}, probability=.2, risk_level='low')
        response = self.client.post(reverse('obj09_followup:simulate', args=[self.patient.pk, c.pk]), {'factor': 'age', 'value': 30})
        self.assertEqual(response.status_code, 400)

    def test_patient_can_add_and_complete_reminder(self):
        self.client.force_login(self.patient_user)
        self.client.post(reverse('obj09_followup:add_reminder', args=[self.patient.pk]), {'title': 'Mesure', 'due_at': '2027-01-01T12:00'})
        reminder = Reminder.objects.get(patient=self.patient)
        self.client.post(reverse('obj09_followup:complete_reminder', args=[self.patient.pk, reminder.pk]))
        reminder.refresh_from_db()
        self.assertTrue(reminder.completed)



class ShapleyTests(TestCase):
    def test_shapley_values_sum_to_difference_from_baseline(self):
        from apps.ml_engine.features import defaults
        from apps.ml_engine.predictor import _heuristic_proba
        from .explain import explain_shapley
        values = defaults('diabetes')
        values['glucose'] = 140
        values['bmi'] = 32
        with patch('apps.objectives.obj09_followup.explain._load_artifact', return_value=None):
            explanation = explain_shapley('diabetes', values)
        difference = _heuristic_proba('diabetes', values) - _heuristic_proba('diabetes', defaults('diabetes'))
        self.assertAlmostEqual(sum(explanation.values()), difference, places=5)

class ReadmissionResearchAccessTests(TestCase):
    def test_page_is_limited_to_doctors(self):
        patient = User.objects.create_user('p2', password='pw')
        self.client.force_login(patient)
        self.assertEqual(self.client.get(reverse('obj09_followup:readmission_research')).status_code, 404)
        doctor = User.objects.create_user('d2', password='pw', role='doctor')
        self.client.force_login(doctor)
        self.assertEqual(self.client.get(reverse('obj09_followup:readmission_research')).status_code, 200)

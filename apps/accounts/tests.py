from django.test import TestCase
from django.urls import reverse

from apps.patients.models import Patient

from .models import User


class RegistrationTests(TestCase):
    def test_register_patient_creates_profile_and_logs_in(self):
        r = self.client.post(reverse("register"), {
            "username": "amel", "first_name": "Amel", "last_name": "B", "email": "a@b.tn",
            "role": "patient", "password1": "S0lid-pass-2026", "password2": "S0lid-pass-2026",
        })
        self.assertRedirects(r, reverse("dashboard"))
        self.assertTrue(Patient.objects.filter(user__username="amel").exists())

    def test_doctor_has_no_patient_profile(self):
        u = User.objects.create_user("doc", password="pass12345!", role="doctor")
        self.assertFalse(Patient.objects.filter(user=u).exists())

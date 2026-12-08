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
        self.assertRedirects(r, reverse("journey_home"), fetch_redirect_response=False)
        self.assertTrue(Patient.objects.filter(user__username="amel").exists())

    def test_doctor_has_no_patient_profile(self):
        u = User.objects.create_user("doc", password="pass12345!", role="doctor")
        self.assertFalse(Patient.objects.filter(user=u).exists())


class LoginPageTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("amina", password="S0lid-pass-2026", role="patient")

    def test_login_page_is_friendly(self):
        page = self.client.get(reverse("login"))
        self.assertContains(page, "Bon retour")
        self.assertContains(page, "Afficher")           # show/hide password button

    def test_wrong_password_shows_a_clear_french_message(self):
        page = self.client.post(reverse("login"), {"username": "amina", "password": "nope"})
        self.assertContains(page, "Identifiant ou mot de passe incorrect")

    def test_login_goes_to_the_role_home_and_next_is_kept(self):
        r = self.client.post(reverse("login"), {"username": "amina", "password": "S0lid-pass-2026"})
        self.assertRedirects(r, reverse("journey_home"), fetch_redirect_response=False)
        self.client.logout()
        r = self.client.post(reverse("login") + "?next=/objectives/", {"username": "amina", "password": "S0lid-pass-2026", "next": "/objectives/"})
        self.assertRedirects(r, "/objectives/", fetch_redirect_response=False)

    def test_already_logged_in_user_skips_the_login_page(self):
        self.client.force_login(self.user)
        self.assertRedirects(self.client.get(reverse("login")), reverse("journey_home"), fetch_redirect_response=False)

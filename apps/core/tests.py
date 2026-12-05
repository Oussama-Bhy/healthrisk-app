from django.test import TestCase
from django.urls import reverse


class CoreTests(TestCase):
    def test_home_and_objectives_are_public(self):
        self.assertEqual(self.client.get(reverse("home")).status_code, 200)
        self.assertEqual(self.client.get(reverse("objectives_index")).status_code, 200)

    def test_dashboard_requires_login(self):
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 302)

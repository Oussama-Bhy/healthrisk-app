from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User


class Objective4SmokeTest(TestCase):
    def test_index_requires_login_then_loads(self):
        url = reverse("obj04_remote_monitoring:index")
        self.assertEqual(self.client.get(url).status_code, 302)
        User.objects.create_user("t", password="pass12345!")
        self.client.login(username="t", password="pass12345!")
        self.assertEqual(self.client.get(url).status_code, 200)

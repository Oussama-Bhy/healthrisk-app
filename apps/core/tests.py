from django.test import TestCase
from django.urls import reverse


class CoreTests(TestCase):
    def test_home_and_objectives_are_public(self):
        self.assertEqual(self.client.get(reverse("home")).status_code, 200)
        self.assertEqual(self.client.get(reverse("objectives_index")).status_code, 200)

    def test_dashboard_requires_login(self):
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 302)

class PatientAccessTests(TestCase):
    def test_other_patient_cannot_view_patient_detail(self):
        from apps.accounts.models import User
        first = User.objects.create_user('first', password='pw')
        second = User.objects.create_user('second', password='pw')
        self.client.force_login(second)
        response = self.client.get(reverse('patient_detail', args=[first.patient_profile.pk]))
        self.assertEqual(response.status_code, 404)

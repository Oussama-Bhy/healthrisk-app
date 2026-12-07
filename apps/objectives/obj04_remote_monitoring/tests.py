from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.patients.models import Patient
from apps.objectives.obj04_remote_monitoring.models import DiabeticMeasurement, RiskAlert


class Objective4SmokeTest(TestCase):
    def setUp(self):
        """Create test users and patient."""
        # Users are auto-linked to patients via signals
        self.patient_user = User.objects.create_user("patient", password="pass12345!", role="patient")
        self.doctor_user = User.objects.create_user("doctor", password="pass12345!", role="doctor")
        
        # Get the auto-created patient profile
        self.patient = self.patient_user.patient_profile
        self.patient.date_of_birth = "1980-01-01"
        self.patient.save()
        self.patient.doctors.add(self.doctor_user)

    def test_index_requires_login_then_loads(self):
        """Test that index requires login."""
        url = reverse("obj04_remote_monitoring:index")
        self.assertEqual(self.client.get(url).status_code, 302)  # Redirect to login
        
        self.client.login(username="patient", password="pass12345!")
        self.assertEqual(self.client.get(url).status_code, 200)  # Loads

    def test_patient_dashboard_loads(self):
        """Test patient dashboard."""
        self.client.login(username="patient", password="pass12345!")
        url = reverse("obj04_remote_monitoring:patient_dashboard")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertIn("measurements", response.context)

    def test_add_measurement_creates_object(self):
        """Test that adding a measurement creates a DiabeticMeasurement."""
        self.client.login(username="patient", password="pass12345!")
        url = reverse("obj04_remote_monitoring:add_measurement")
        
        data = {
            "glucose": 125,
            "blood_pressure": 120,
            "bmi": 28.5,
            "cholesterol": 200,
            "notes": "After breakfast"
        }
        
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, 302)  # Redirect after success
        self.assertEqual(DiabeticMeasurement.objects.count(), 1)
        
        m = DiabeticMeasurement.objects.first()
        self.assertEqual(m.glucose, 125)
        self.assertEqual(m.blood_pressure, 120)

    def test_doctor_dashboard_loads(self):
        """Test doctor dashboard."""
        self.client.login(username="doctor", password="pass12345!")
        url = reverse("obj04_remote_monitoring:doctor_dashboard")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertIn("alerts", response.context)

    def test_alert_detail_loads(self):
        """Test alert detail page."""
        # Create measurement
        m = DiabeticMeasurement.objects.create(
            patient=self.patient,
            glucose=125,
            blood_pressure=120,
            bmi=28.5,
        )
        
        # Create alert
        alert = RiskAlert.objects.create(
            patient=self.patient,
            doctor=self.doctor_user,
            previous_risk=50,
            current_risk=65,
            risk_increase=15,
            measurement=m,
        )
        
        self.client.login(username="doctor", password="pass12345!")
        url = reverse("obj04_remote_monitoring:alert_detail", args=[alert.id])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["alert"], alert)

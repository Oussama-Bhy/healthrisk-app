"""Tests for the setup_demo command. Training is mocked: these tests check the orchestration, not the models."""
import os
import tempfile
from io import StringIO
from pathlib import Path
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from apps.accounts.models import User
from apps.core.management.commands import setup_demo
from apps.patients.models import Patient


class SetupDemoTests(TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data = Path(self.tmp.name) / "data"
        self.models = Path(self.tmp.name) / "models"
        self.data.mkdir(); self.models.mkdir()
        for patcher in (
            mock.patch.object(setup_demo, "DATA_DIR", self.data),
            mock.patch.dict(os.environ, {"SCREENING_ARTIFACT_DIR": str(self.models), "NO_SHOW_ARTIFACT": str(self.models / "no_show.joblib")}),
        ):
            patcher.start(); self.addCleanup(patcher.stop)
        # the Django test runner turns DEBUG off, and the command refuses to run then: switch it on for these tests
        settings_override = override_settings(ML_ARTIFACTS_DIR=self.models, DEBUG=True)
        settings_override.enable(); self.addCleanup(settings_override.disable)

    def run_command(self, *args):
        out = StringIO()
        call_command("setup_demo", *args, stdout=out)
        return out.getvalue()

    def test_creates_demo_accounts_and_links_them(self):
        out = self.run_command("--skip-train", "--skip-download", "--password", "Demo-pass-2026")
        doctor, patient = User.objects.get(username="docteur_demo"), User.objects.get(username="patient_demo")
        self.assertEqual(doctor.role, "doctor"); self.assertEqual(patient.role, "patient")
        self.assertTrue(doctor.check_password("Demo-pass-2026"))
        self.assertIn(doctor, Patient.objects.get(user=patient).doctors.all())
        self.assertIn("patient_demo", out)

    def test_demo_clinic_has_a_secretary_and_a_seeded_agenda(self):
        from apps.objectives.obj10_no_show.models import Appointment
        self.run_command("--skip-train", "--skip-download", "--password", "Demo-pass-2026")
        self.assertEqual(User.objects.get(username="secretaire_demo").role, "secretary")
        demo = Patient.objects.get(user__username="patient_demo")
        self.assertEqual(demo.appointments.filter(status="missed").count(), 1)
        self.assertEqual(demo.appointments.filter(status="booked").count(), 1)
        total = Appointment.objects.count()
        self.assertGreaterEqual(total, 9)
        self.assertFalse(User.objects.get(username="amina_demo").has_usable_password())
        self.run_command("--skip-train", "--skip-download")
        self.assertEqual(Appointment.objects.count(), total)    # seeded once only

    def test_second_run_changes_nothing_and_keeps_passwords(self):
        self.run_command("--skip-train", "--skip-download", "--password", "Demo-pass-2026")
        out = self.run_command("--skip-train", "--skip-download", "--password", "Other-pass-2026")
        self.assertEqual(User.objects.filter(username__in=["docteur_demo", "patient_demo"]).count(), 2)
        self.assertTrue(User.objects.get(username="docteur_demo").check_password("Demo-pass-2026"))
        self.assertEqual(Patient.objects.get(user__username="patient_demo").doctors.count(), 1)
        self.assertIn("mot de passe inchangé", out)

    def test_reset_passwords_flag_resets_them(self):
        self.run_command("--skip-train", "--skip-download", "--password", "Demo-pass-2026")
        self.run_command("--skip-train", "--skip-download", "--password", "Other-pass-2026", "--reset-passwords")
        self.assertTrue(User.objects.get(username="docteur_demo").check_password("Other-pass-2026"))

    def test_random_password_is_generated_when_none_given(self):
        out = self.run_command("--skip-train", "--skip-download")
        self.assertFalse(User.objects.get(username="docteur_demo").check_password("demo"))
        self.assertIn("docteur_demo /", out)

    def test_missing_datasets_are_reported_not_fatal(self):
        out = self.run_command("--skip-download", "--skip-accounts")
        self.assertIn("MANQUANT", out)
        self.assertIn("framingham.csv", out)
        self.assertIn("NS_no_show_appointments.csv", out)
        self.assertFalse(User.objects.filter(username="docteur_demo").exists())

    def test_trains_every_model_whose_files_are_present(self):
        for name in ("D9_pima_diabetes.csv", "D8_early_diabetes.csv", "D1_heart_comprehensive.csv", "framingham.csv",
                     "diabetes_binary_health_indicators_BRFSS2015.csv", "NS_no_show_appointments.csv"):
            (self.data / name).write_text("x")
        calls = []
        with mock.patch.object(setup_demo, "call_command", side_effect=lambda *a, **k: calls.append(a)):
            out = self.run_command("--skip-download", "--skip-accounts")
        self.assertIn(("train_baseline", "--disease", "heart"), calls)
        self.assertIn(("train_baseline", "--disease", "diabetes"), calls)
        self.assertIn(("train_baseline", "--disease", "diabetes_symptoms"), calls)
        self.assertIn(("train_screening", "--kind", "heart"), calls)
        self.assertIn(("train_screening", "--kind", "diabetes"), calls)
        self.assertIn(("train_no_show",), calls)
        self.assertNotIn("MANQUANT", out)

    def test_existing_models_are_not_retrained_unless_asked(self):
        for name in ("D9_pima_diabetes.csv", "D8_early_diabetes.csv", "D1_heart_comprehensive.csv", "framingham.csv",
                     "diabetes_binary_health_indicators_BRFSS2015.csv", "NS_no_show_appointments.csv"):
            (self.data / name).write_text("x")
        for artifact in ("diabetes.joblib", "diabetes_symptoms.joblib", "heart.joblib", "screening_heart.joblib",
                         "screening_diabetes.joblib", "no_show.joblib"):
            (self.models / artifact).write_text("x")
        calls = []
        with mock.patch.object(setup_demo, "call_command", side_effect=lambda *a, **k: calls.append(a)):
            self.run_command("--skip-download", "--skip-accounts")
            self.assertEqual(calls, [])
            self.run_command("--skip-download", "--skip-accounts", "--retrain")
        self.assertEqual(len(calls), 6)

    def test_a_failing_training_does_not_stop_the_others(self):
        for name in ("D9_pima_diabetes.csv", "framingham.csv"):
            (self.data / name).write_text("x")

        def fake(*args, **kwargs):
            if args[0] == "train_baseline":
                raise CommandError("boom")
        with mock.patch.object(setup_demo, "call_command", side_effect=fake):
            out = self.run_command("--skip-download", "--skip-accounts")
        self.assertIn("ÉCHEC", out)
        self.assertIn("boom", out)
        self.assertIn("modèle entraîné", out)   # the screening heart job still ran

    @override_settings(DEBUG=False)
    def test_refuses_to_run_without_debug_unless_forced(self):
        with self.assertRaises(CommandError):
            self.run_command("--skip-train", "--skip-download")
        self.assertFalse(User.objects.filter(username="docteur_demo").exists())
        self.run_command("--skip-train", "--skip-download", "--force")
        self.assertTrue(User.objects.filter(username="docteur_demo").exists())

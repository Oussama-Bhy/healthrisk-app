"""Tests of the patient / clinic pathway of objective 10 (booking, agenda, detail, journey home pages)."""
import os
import tempfile
from datetime import date, timedelta
from pathlib import Path

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.patients.models import Consultation

from . import modeling
from .models import Appointment
from .test_pipeline import synthetic


def next_workday(offset=7):
    day = timezone.localdate() + timedelta(days=offset)
    while day.weekday() == 6:
        day += timedelta(days=1)
    return day


class ModelMixin:
    """Train a tiny model once and point the app to it (same trick as in tests.py)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        X, y, groups = synthetic()
        models = {"Random Forest": ("bagging", modeling.make_models()["Random Forest"][1])}
        results, oof = modeling.cross_validate(X, y, groups, models=models, n_splits=3, verbose=False)
        model = modeling.make_models()["Random Forest"][1].fit(X, y)
        art = modeling.make_artifact(model, "Random Forest", X, y, oof["Random Forest"], {"dataset": "synthetic", "patients": 1}, results.iloc[0].to_dict())
        cls._tmp = tempfile.TemporaryDirectory()
        path = str(Path(cls._tmp.name) / "no_show.joblib")
        modeling.save_artifact(art, path)
        cls._old = os.environ.get("NO_SHOW_ARTIFACT")
        os.environ["NO_SHOW_ARTIFACT"] = path

    @classmethod
    def tearDownClass(cls):
        os.environ.pop("NO_SHOW_ARTIFACT", None)
        if cls._old is not None:
            os.environ["NO_SHOW_ARTIFACT"] = cls._old
        cls._tmp.cleanup()
        super().tearDownClass()


class PathwayBase(ModelMixin, TestCase):
    def setUp(self):
        self.doctor = User.objects.create_user("doc", password="pass12345!", role="doctor", first_name="Sami", last_name="Ben Ali")
        self.other_doctor = User.objects.create_user("doc2", password="pass12345!", role="doctor")
        self.secretary = User.objects.create_user("sec", password="pass12345!", role="secretary")
        self.user = User.objects.create_user("amina", password="pass12345!", role="patient", first_name="Amina")
        self.patient = self.user.patient_profile
        self.patient.date_of_birth = date(2000, 5, 17)
        self.patient.save()

    def book(self, **extra):
        data = {"doctor": self.doctor.pk, "appointment_date": next_workday().isoformat()}
        data.update(extra)
        self.client.force_login(self.user)
        return self.client.post(reverse("obj10_no_show:book"), data)

    def past(self, offset, status, patient=None, doctor=None):
        return Appointment.objects.create(patient=patient or self.patient, doctor=doctor or self.doctor,
                                          appointment_date=timezone.localdate() + timedelta(days=offset), status=status)


class BookingTests(PathwayBase):
    def test_patient_books_and_the_risk_is_stored_for_the_clinic(self):
        r = self.book()
        self.assertRedirects(r, reverse("obj10_no_show:mine"))
        a = Appointment.objects.get()
        self.assertEqual((a.patient, a.doctor), (self.patient, self.doctor))
        self.assertIn(a.risk_level, {"low", "moderate", "high"})
        self.assertIsNotNone(a.risk_score)
        self.assertEqual(a.model_name, "Random Forest")

    def test_booking_links_the_patient_to_the_doctor(self):
        self.book()
        self.assertIn(self.doctor, self.patient.doctors.all())

    def test_the_patient_never_sees_the_risk(self):
        self.book()
        page = self.client.get(reverse("obj10_no_show:mine"), follow=True)
        self.assertNotContains(page, "Risque d'absence")
        self.assertNotContains(page, "Probabilité")

    def test_history_is_read_from_the_database(self):
        self.past(-40, "attended"); self.past(-30, "missed"); self.past(-20, "missed"); self.past(-5, "booked")
        self.past(15, "booked", doctor=self.other_doctor)
        self.book()
        inputs = Appointment.objects.latest("id").inputs
        self.assertEqual(inputs["prev_appts"], 3)       # the past appointment with no recorded outcome is not counted
        self.assertEqual(inputs["prev_noshows"], 2)
        self.assertEqual(inputs["pending_other"], 1)    # the other appointment still to come

    def test_recorded_absences_raise_the_next_score(self):
        self.book()
        clean = Appointment.objects.get()
        clean.delete()
        for offset in (-40, -30, -20, -10):
            self.past(offset, "missed")
        self.book()
        self.assertGreaterEqual(Appointment.objects.latest("id").risk_score, clean.risk_score)

    def test_age_comes_from_the_date_of_birth(self):
        self.book()
        expected = timezone.localdate().year - 2000 - ((timezone.localdate().month, timezone.localdate().day) < (5, 17))
        self.assertEqual(Appointment.objects.get().inputs["age"], expected)

    def test_lead_time_is_the_gap_between_today_and_the_chosen_day(self):
        self.book(appointment_date=next_workday(10).isoformat())
        a = Appointment.objects.get()
        self.assertEqual(a.inputs["lead_days"], (a.appointment_date - timezone.localdate()).days)

    def test_date_of_birth_is_asked_once_and_saved(self):
        self.patient.date_of_birth = None
        self.patient.save()
        r = self.book()
        self.assertEqual(r.status_code, 200)    # form shown again: the date of birth is required
        self.assertFalse(Appointment.objects.exists())
        r = self.book(date_of_birth="1990-02-01")
        self.assertRedirects(r, reverse("obj10_no_show:mine"))
        self.patient.refresh_from_db()
        self.assertEqual(self.patient.date_of_birth, date(1990, 2, 1))

    def test_invalid_days_are_rejected(self):
        sunday = timezone.localdate() + timedelta(days=(6 - timezone.localdate().weekday()) % 7 or 7)
        for bad in (timezone.localdate() - timedelta(days=1), sunday, timezone.localdate() + timedelta(days=200)):
            self.book(appointment_date=bad.isoformat())
        self.assertFalse(Appointment.objects.exists())

    def test_no_double_booking_with_the_same_doctor_on_the_same_day(self):
        self.book(); self.book()
        self.assertEqual(Appointment.objects.count(), 1)

    def test_the_latest_self_assessment_is_attached(self):
        c = Consultation.objects.create(patient=self.patient, disease="diabetes_symptoms", probability=0.7, risk_level="high", notes="Auto-évaluation")
        self.book()
        self.assertEqual(Appointment.objects.get().consultation, c)

    def test_booking_works_when_no_model_is_trained(self):
        old = os.environ["NO_SHOW_ARTIFACT"]
        os.environ["NO_SHOW_ARTIFACT"] = "/nonexistent/no_show.joblib"
        try:
            self.book()
        finally:
            os.environ["NO_SHOW_ARTIFACT"] = old
        a = Appointment.objects.get()
        self.assertIsNone(a.risk_score); self.assertEqual(a.risk_level, "")

    def test_only_patients_can_book(self):
        self.client.force_login(self.doctor)
        self.assertEqual(self.client.get(reverse("obj10_no_show:book")).status_code, 403)

    def test_login_required(self):
        self.assertEqual(self.client.get(reverse("obj10_no_show:book")).status_code, 302)

    def test_patient_can_cancel_only_their_own_appointment(self):
        mine = self.past(5, "booked")
        other_user = User.objects.create_user("autre", password="pass12345!", role="patient")
        theirs = self.past(6, "booked", patient=other_user.patient_profile)
        self.client.force_login(self.user)
        self.client.post(reverse("obj10_no_show:cancel", args=[theirs.pk]))
        theirs.refresh_from_db(); self.assertEqual(theirs.status, "booked")
        self.client.post(reverse("obj10_no_show:cancel", args=[mine.pk]))
        mine.refresh_from_db(); self.assertEqual(mine.status, "cancelled")


class ClinicTests(PathwayBase):
    def setUp(self):
        super().setUp()
        self.a1 = self.make(self.doctor, "high", 0.6, 3)
        self.a2 = self.make(self.other_doctor, "low", 0.1, 4)

    def make(self, doctor, level, score, offset):
        return Appointment.objects.create(patient=self.patient, doctor=doctor, appointment_date=next_workday(offset),
                                          risk_level=level, risk_score=score, inputs={"age": 30, "lead_days": offset})

    def test_doctor_sees_only_their_own_appointments(self):
        self.client.force_login(self.doctor)
        page = self.client.get(reverse("obj10_no_show:agenda") + "?period=all")
        self.assertEqual([a.pk for a in page.context["appointments"]], [self.a1.pk])
        self.assertEqual(self.client.get(reverse("obj10_no_show:appointment", args=[self.a2.pk])).status_code, 404)

    def test_secretary_sees_the_whole_clinic(self):
        self.client.force_login(self.secretary)
        page = self.client.get(reverse("obj10_no_show:agenda") + "?period=all")
        self.assertEqual({a.pk for a in page.context["appointments"]}, {self.a1.pk, self.a2.pk})

    def test_default_agenda_shows_far_appointments_and_tabs_carry_counts(self):
        far = self.make(self.doctor, "moderate", 0.3, 20)     # well beyond 7 days
        self.client.force_login(self.doctor)
        page = self.client.get(reverse("obj10_no_show:agenda"))
        self.assertIn(far.pk, [a.pk for a in page.context["appointments"]])
        self.assertEqual(page.context["counts"]["all"], 2)
        self.assertContains(page, "Tous à venir (2)")

    def test_patient_cannot_open_the_agenda(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("obj10_no_show:agenda")).status_code, 403)
        self.assertEqual(self.client.get(reverse("obj10_no_show:appointment", args=[self.a1.pk])).status_code, 403)

    def test_riskiest_first_when_sorted_by_risk(self):
        self.client.force_login(self.secretary)
        page = self.client.get(reverse("obj10_no_show:agenda") + "?period=all&sort=risk")
        self.assertEqual([a.pk for a in page.context["appointments"]], [self.a1.pk, self.a2.pk])

    def test_cancelled_appointments_are_not_in_the_agenda(self):
        self.a1.status = "cancelled"; self.a1.save()
        self.client.force_login(self.secretary)
        page = self.client.get(reverse("obj10_no_show:agenda") + "?period=all")
        self.assertNotIn(self.a1, page.context["appointments"])

    def test_detail_shows_risk_factors_and_action(self):
        self.a1.factors = [{"feature": "lead_days", "text": "délai de 21 jours", "points": 11.5}]
        self.a1.save()
        self.client.force_login(self.doctor)
        page = self.client.get(reverse("obj10_no_show:appointment", args=[self.a1.pk]))
        self.assertContains(page, "délai de 21 jours")
        self.assertContains(page, "Action conseillée")
        self.assertContains(page, "60 %")

    def test_secretary_does_not_see_the_medical_self_assessment(self):
        c = Consultation.objects.create(patient=self.patient, disease="diabetes_symptoms", probability=0.8, risk_level="high")
        self.a1.consultation = c; self.a1.save()
        self.client.force_login(self.secretary)
        page = self.client.get(reverse("obj10_no_show:appointment", args=[self.a1.pk]))
        self.assertNotContains(page, "Auto-évaluation du diabète")
        self.client.force_login(self.doctor)
        page = self.client.get(reverse("obj10_no_show:appointment", args=[self.a1.pk]))
        self.assertContains(page, "Auto-évaluation du diabète")

    def test_reminder_can_be_ticked_and_noted(self):
        self.client.force_login(self.secretary)
        self.client.post(reverse("obj10_no_show:appointment", args=[self.a1.pk]), {"action": "reminder", "reminder_done": "1", "note": "joint"})
        self.a1.refresh_from_db()
        self.assertTrue(self.a1.reminder_done); self.assertEqual(self.a1.note, "joint")
        self.assertFalse(self.a1.needs_reminder)

    def test_outcome_cannot_be_set_before_the_day(self):
        self.client.force_login(self.secretary)
        self.client.post(reverse("obj10_no_show:appointment", args=[self.a1.pk]), {"action": "missed"})
        self.a1.refresh_from_db(); self.assertEqual(self.a1.status, "booked")

    def test_recorded_outcome_feeds_the_next_booking_history(self):
        past = Appointment.objects.create(patient=self.patient, doctor=self.doctor, appointment_date=timezone.localdate(), status="booked")
        self.client.force_login(self.doctor)
        self.client.post(reverse("obj10_no_show:appointment", args=[past.pk]), {"action": "missed"})
        past.refresh_from_db(); self.assertEqual(past.status, "missed")
        # the day has not passed yet, so it counts as history from tomorrow: simulate that by moving it into the past
        past.appointment_date = timezone.localdate() - timedelta(days=1); past.save()
        self.client.force_login(self.user)
        self.client.post(reverse("obj10_no_show:book"), {"doctor": self.doctor.pk, "appointment_date": next_workday(20).isoformat()})
        inputs = Appointment.objects.latest("id").inputs
        self.assertEqual((inputs["prev_appts"], inputs["prev_noshows"]), (1, 1))

    def test_confirm_and_cancel(self):
        self.client.force_login(self.doctor)
        url = reverse("obj10_no_show:appointment", args=[self.a1.pk])
        self.client.post(url, {"action": "confirm"}); self.a1.refresh_from_db(); self.assertEqual(self.a1.status, "confirmed")
        self.client.post(url, {"action": "cancel"}); self.a1.refresh_from_db(); self.assertEqual(self.a1.status, "cancelled")


class JourneyHomeTests(PathwayBase):
    URL = "journey_home"

    def test_login_required(self):
        self.assertEqual(self.client.get(reverse(self.URL)).status_code, 302)

    def test_patient_home(self):
        self.client.force_login(self.user)
        page = self.client.get(reverse(self.URL))
        self.assertContains(page, "Espace patient")
        self.assertContains(page, reverse("obj03_self_assessment:index"))
        self.assertContains(page, reverse("obj10_no_show:book"))

    def test_patient_home_shows_the_next_appointment(self):
        Appointment.objects.create(patient=self.patient, doctor=self.doctor, appointment_date=next_workday(5))
        self.client.force_login(self.user)
        self.assertContains(self.client.get(reverse(self.URL)), "Prochain rendez-vous")

    def test_doctor_and_secretary_get_the_clinic_home(self):
        for user, label in ((self.doctor, "Espace médecin"), (self.secretary, "Espace secrétariat")):
            self.client.force_login(user)
            self.assertContains(self.client.get(reverse(self.URL)), label)

    def test_clinic_home_lists_reminders_to_make(self):
        Appointment.objects.create(patient=self.patient, doctor=self.doctor, appointment_date=next_workday(2), risk_level="high", risk_score=0.7)
        self.client.force_login(self.secretary)
        page = self.client.get(reverse(self.URL))
        self.assertEqual(page.context["to_remind_total"], 1)

    def test_navigation_depends_on_the_role(self):
        self.client.force_login(self.user)
        self.assertContains(self.client.get(reverse(self.URL)), "Mes rendez-vous")
        self.client.force_login(self.secretary)
        page = self.client.get(reverse(self.URL))
        self.assertContains(page, "Agenda")
        self.assertNotContains(page, "Mes rendez-vous")


class SelfAssessmentLinkTests(TestCase):
    def test_login_redirect_goes_to_the_pathway_home(self):
        User.objects.create_user("p", password="pass12345!", role="patient")
        r = self.client.post(reverse("login"), {"username": "p", "password": "pass12345!"})
        self.assertRedirects(r, reverse("journey_home"), fetch_redirect_response=False)

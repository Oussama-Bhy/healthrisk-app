"""Objective 10 in the clinic: an appointment booked by a patient, with the risk of absence computed at booking.

The risk is for the clinic side only (doctor, secretary). The patient never sees it: the score is there to decide who to
remind, not to judge the patient.
"""
from django.conf import settings
from django.db import models
from django.utils import timezone

RISK_LABELS = {"high": "Élevé", "moderate": "Moyen", "low": "Faible"}


class Appointment(models.Model):
    class Status(models.TextChoices):
        BOOKED = "booked", "Réservé"
        CONFIRMED = "confirmed", "Confirmé"
        ATTENDED = "attended", "Venu"
        MISSED = "missed", "Absent"
        CANCELLED = "cancelled", "Annulé"

    OPEN = (Status.BOOKED, Status.CONFIRMED)          # still to come
    RESOLVED = (Status.ATTENDED, Status.MISSED)       # the outcome is known: used as history for the next booking

    patient = models.ForeignKey("patients.Patient", on_delete=models.CASCADE, related_name="appointments")
    doctor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="appointments",
                               limit_choices_to={"role": "doctor"})
    appointment_date = models.DateField()
    booked_at = models.DateTimeField(default=timezone.now)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.BOOKED)

    # Risk of absence, computed when the appointment is booked (empty if no model was trained).
    risk_score = models.FloatField(null=True, blank=True)
    risk_level = models.CharField(max_length=10, blank=True)
    factors = models.JSONField(default=list, blank=True)
    inputs = models.JSONField(default=dict, blank=True)
    model_name = models.CharField(max_length=80, blank=True)

    # Objective 3 result attached by the patient (so the doctor sees why the visit was requested).
    consultation = models.ForeignKey("patients.Consultation", null=True, blank=True, on_delete=models.SET_NULL,
                                     related_name="appointments")
    reminder_done = models.BooleanField(default=False)
    note = models.TextField(blank=True)

    class Meta:
        ordering = ["appointment_date", "id"]

    def __str__(self):
        return f"{self.patient} - {self.appointment_date} - {self.get_status_display()}"

    @property
    def is_open(self):
        return self.status in self.OPEN

    @property
    def risk_percent(self):
        return None if self.risk_score is None else round(self.risk_score * 100)

    @property
    def risk_label(self):
        return RISK_LABELS.get(self.risk_level, "")

    @property
    def needs_reminder(self):
        return self.is_open and self.risk_level in ("high", "moderate") and not self.reminder_done

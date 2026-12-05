from django.conf import settings
from django.db import models


class Patient(models.Model):
    class Sex(models.TextChoices):
        FEMALE = "F", "Femme"
        MALE = "M", "Homme"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="patient_profile"
    )
    date_of_birth = models.DateField(null=True, blank=True)
    sex = models.CharField(max_length=1, choices=Sex.choices, blank=True)
    # A patient can be followed by several doctors.
    doctors = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="followed_patients",
        limit_choices_to={"role": "doctor"},
    )

    def __str__(self):
        return self.user.get_full_name() or self.user.username


class Consultation(models.Model):
    """One risk prediction, saved so we can draw the risk history over time."""

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="consultations")
    doctor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="consultations_made",
    )
    disease = models.CharField(max_length=30)
    inputs = models.JSONField(default=dict)
    probability = models.FloatField()
    risk_level = models.CharField(max_length=10)
    contributions = models.JSONField(default=dict, blank=True)  # feature -> impact on risk
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.patient} - {self.disease} - {self.probability:.0%}"

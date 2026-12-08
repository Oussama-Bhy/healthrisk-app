from django.conf import settings
from django.db import models


class ScreeningEvaluation(models.Model):
    """One screening done by a doctor. Only the doctor who made it can see it.

    No patient name: `reference` is an optional internal code chosen by the doctor (validated in the form)."""

    class Decision(models.TextChoices):
        PENDING = "pending", "À décider"
        NONE = "none", "Aucune action particulière"
        LIFESTYLE = "lifestyle", "Conseils hygiéno-diététiques"
        EXAMS = "exams", "Examens complémentaires prescrits"
        REFERRAL = "referral", "Orientation vers un spécialiste"

    doctor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="screening_evaluations")
    created_at = models.DateTimeField(auto_now_add=True)
    reference = models.CharField(max_length=20, blank=True)
    inputs = models.JSONField(default=dict)
    heart_percent = models.FloatField(null=True, blank=True)
    heart_level = models.CharField(max_length=10, blank=True)
    diabetes_percent = models.FloatField(null=True, blank=True)
    diabetes_level = models.CharField(max_length=10, blank=True)
    factors = models.JSONField(default=dict, blank=True)
    decision = models.CharField(max_length=12, choices=Decision.choices, default=Decision.PENDING)
    follow_up_date = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Dépistage {self.pk} ({self.reference or 'sans référence'})"

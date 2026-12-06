from django.conf import settings
from django.db import models
from apps.patients.models import Consultation, Patient


class Review(models.Model):
    consultation = models.OneToOneField(Consultation, on_delete=models.CASCADE, related_name='followup_review')
    advice = models.TextField()
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    reviewed_at = models.DateTimeField(auto_now_add=True)


class Reminder(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='followup_reminders')
    title = models.CharField(max_length=200)
    due_at = models.DateTimeField()
    completed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['completed', 'due_at']

class PredictionMetadata(models.Model):
    consultation = models.OneToOneField(Consultation, on_delete=models.CASCADE, related_name='followup_metadata')
    source = models.CharField(max_length=20)
    dataset = models.CharField(max_length=100, blank=True)

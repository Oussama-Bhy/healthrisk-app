from django.conf import settings
from django.db import models
from apps.patients.models import Patient


class DiabeticMeasurement(models.Model):
    """Regular measurements tracked for a diabetic patient."""
    
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="diabetic_measurements")
    
    # Core measurements
    glucose = models.FloatField(help_text="Glycémie (mg/dL)")
    blood_pressure = models.FloatField(help_text="Tension artérielle (mmHg)")
    bmi = models.FloatField(help_text="Indice de masse corporelle")
    cholesterol = models.FloatField(null=True, blank=True, help_text="Cholestérol (mg/dL)")
    
    # Context
    date_measured = models.DateTimeField(auto_now_add=True)  # Changed from DateField
    created_at = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True, help_text="Notes du patient ou du médecin")
    
    # ML Risk calculation
    risk = models.FloatField(null=True, blank=True, help_text="Risque ML calculé (%)")
    
    class Meta:
        ordering = ["-date_measured"]
        verbose_name = "Mesure diabétique"
        verbose_name_plural = "Mesures diabétiques"
    
    def __str__(self):
        return f"{self.patient} - {self.date_measured}"


class RiskAlert(models.Model):
    """Alert generated when patient's measurements worsen significantly."""
    
    STATUS_CHOICES = [
        ("new", "Nouveau"),
        ("acknowledged", "Accusé de réception"),
        ("addressed", "Traité"),
    ]
    
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="risk_alerts")
    doctor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="patient_alerts", limit_choices_to={"role": "doctor"}
    )
    
    # Risk details
    previous_risk = models.FloatField(help_text="Risque précédent (%)")
    current_risk = models.FloatField(help_text="Risque courant (%)")
    risk_increase = models.FloatField(help_text="Augmentation du risque (%)")
    
    # Measurements that triggered alert
    measurement = models.ForeignKey(DiabeticMeasurement, on_delete=models.CASCADE)
    
    # Status tracking
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="new")
    created_at = models.DateTimeField(auto_now_add=True)
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    addressed_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Alerte de risque"
        verbose_name_plural = "Alertes de risque"
    
    def __str__(self):
        return f"Alerte {self.patient} - Risque: {self.current_risk:.1f}%"


class DoctorMessage(models.Model):
    """Messages sent by doctor to patient."""
    
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="doctor_messages")
    doctor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="sent_messages", limit_choices_to={"role": "doctor"}
    )
    
    # Alert context
    alert = models.ForeignKey(RiskAlert, on_delete=models.CASCADE, null=True, blank=True)
    
    # Message content
    message = models.TextField(help_text="Message du médecin")
    is_read = models.BooleanField(default=False)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Message du médecin"
        verbose_name_plural = "Messages du médecin"
    
    def __str__(self):
        return f"Message de {self.doctor} à {self.patient} - {self.created_at}"

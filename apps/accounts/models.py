from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        PATIENT = "patient", "Patient"
        DOCTOR = "doctor", "Médecin"
        SECRETARY = "secretary", "Secrétaire"
        INSTITUTION = "institution", "Institution"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.PATIENT)

    @property
    def is_doctor(self):
        return self.role == self.Role.DOCTOR

    @property
    def is_patient(self):
        return self.role == self.Role.PATIENT

    @property
    def is_secretary(self):
        return self.role == self.Role.SECRETARY

    @property
    def is_clinic_staff(self):
        """Doctors and secretaries work on the clinic side of the site (agenda, patient files)."""
        return self.role in (self.Role.DOCTOR, self.Role.SECRETARY)

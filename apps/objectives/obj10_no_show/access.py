"""Who can see which appointments."""
from .models import Appointment


def is_clinic_staff(user) -> bool:
    return user.is_authenticated and (getattr(user, "role", "") in ("doctor", "secretary") or user.is_superuser)


def is_patient(user) -> bool:
    return user.is_authenticated and hasattr(user, "patient_profile")


def can_see_medical_details(user) -> bool:
    """The secretary sees the risk of absence, not the medical content of the patient's self-assessment."""
    return user.is_authenticated and (getattr(user, "role", "") == "doctor" or user.is_superuser)


def visible_appointments(user):
    """A doctor sees their own appointments; the secretary (and a superuser) see the whole clinic."""
    qs = Appointment.objects.select_related("patient__user", "doctor", "consultation")
    if getattr(user, "role", "") == "doctor" and not user.is_superuser:
        qs = qs.filter(doctor=user)
    return qs

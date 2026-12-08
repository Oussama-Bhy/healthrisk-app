"""Home pages of the two sessions of the care pathway: the patient's and the clinic's (doctor, secretary).

Nothing is computed here that an objective does not already compute: each card links to the objective that owns the
feature and shows its latest state, so a visitor can follow the pathway from step to step.
"""
from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils import timezone

from apps.objectives.obj04_remote_monitoring.models import RiskAlert
from apps.objectives.obj10_no_show.access import visible_appointments
from apps.objectives.obj10_no_show.models import Appointment
from apps.objectives.obj03_self_assessment.advice import DISEASE as SELF_ASSESSMENT_DISEASE

LEVEL_TITLES = {"low": "Risque faible", "moderate": "Risque modéré", "high": "Risque élevé"}


@login_required
def home(request):
    user = request.user
    if getattr(user, "role", "") in ("doctor", "secretary"):
        return clinic_home(request)
    if hasattr(user, "patient_profile"):
        return patient_home(request)
    return redirect("objectives_index")


def patient_home(request):
    patient = request.user.patient_profile
    today = timezone.localdate()
    assessment = patient.consultations.filter(disease=SELF_ASSESSMENT_DISEASE).order_by("-created_at").first()
    next_appointment = (patient.appointments.filter(status__in=Appointment.OPEN, appointment_date__gte=today)
                        .select_related("doctor").order_by("appointment_date").first())
    return render(request, "journey/patient_home.html", {
        "assessment": assessment,
        "assessment_title": LEVEL_TITLES.get(assessment.risk_level, "") if assessment else "",
        "next_appointment": next_appointment,
        "doctors": patient.doctors.all(),
        "new_alerts": patient.risk_alerts.filter(status="new").count(),
        "unread_messages": patient.doctor_messages.filter(is_read=False).count(),
        "measurements": patient.diabetic_measurements.count(),
    })


def clinic_home(request):
    user = request.user
    today = timezone.localdate()
    appointments = visible_appointments(user)
    open_appointments = appointments.filter(status__in=Appointment.OPEN)
    week = open_appointments.filter(appointment_date__gte=today, appointment_date__lte=today + timedelta(days=7))
    to_remind = [a for a in week if a.needs_reminder]
    to_remind.sort(key=lambda a: (a.risk_level != "high", -(a.risk_score or 0), a.appointment_date))
    is_doctor = user.role == "doctor"
    return render(request, "journey/clinic_home.html", {
        "is_doctor": is_doctor,
        "today_count": open_appointments.filter(appointment_date=today).count(),
        "week_count": week.count(),
        "to_remind": to_remind[:5],
        "to_remind_total": len(to_remind),
        "to_record": open_appointments.filter(appointment_date__lt=today).count(),
        "new_alerts": RiskAlert.objects.filter(doctor=user, status="new").count() if is_doctor else 0,
        "patients_followed": user.followed_patients.count() if is_doctor else 0,
    })

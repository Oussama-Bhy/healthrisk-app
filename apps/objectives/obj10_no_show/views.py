from datetime import timedelta
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.core.objectives_catalog import OBJECTIVES
from apps.patients.models import Consultation

from . import modeling
from .access import can_see_medical_details, is_clinic_staff, is_patient, visible_appointments
from .advice import DISCLAIMER, LEVELS, LIMITS, NOT_TRAINED
from .forms import AppointmentForm, BookingForm
from .models import Appointment
from .service import age_on, score_booking

OBJECTIVE = next(o for o in OBJECTIVES if o["n"] == 10)


@login_required
def index(request):
    """Reception staff enter the appointment details and get a risk level and a suggested action.
    Nothing is stored: no patient name or identifier is asked for."""
    artifact = modeling.load_artifact()
    context = {"objective": OBJECTIVE, "disclaimer": DISCLAIMER, "limits": LIMITS, "trained": artifact is not None}
    if artifact is None:
        context.update(form=AppointmentForm(), not_trained=NOT_TRAINED)
        return render(request, "obj10_no_show/predict.html", context)

    if request.method == "POST":
        form = AppointmentForm(request.POST)
        if form.is_valid():
            result = modeling.predict_one(artifact, form.cleaned_data["row"])
            context.update(result=result, level=LEVELS[result["level"]])
    else:
        form = AppointmentForm()
    context.update(form=form, model_name=artifact["model_name"], metrics=artifact["metrics"],
                   budget_percent=round(artifact["budget"] * 100))
    return render(request, "obj10_no_show/predict.html", context)


# ---------------------------------------------------------------------------------------------------------------
# Patient side
# ---------------------------------------------------------------------------------------------------------------
SELF_ASSESSMENT_DISEASE = "diabetes_symptoms"   # objective 3
ASSESSMENT_MAX_AGE_DAYS = 60


def patient_only(view):
    @wraps(view)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not is_patient(request.user):
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return wrapper


def staff_only(view):
    @wraps(view)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not is_clinic_staff(request.user):
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return wrapper


def recent_assessment(patient):
    """The latest self-assessment (objective 3) saved by the patient, if recent enough to be useful to the doctor."""
    since = timezone.now() - timedelta(days=ASSESSMENT_MAX_AGE_DAYS)
    return patient.consultations.filter(disease=SELF_ASSESSMENT_DISEASE, created_at__gte=since).order_by("-created_at").first()


@patient_only
def book(request):
    """The patient picks a doctor and a day. The risk of absence is computed here from the database and stored for the
    clinic, but NOT shown to the patient."""
    patient = request.user.patient_profile
    form = BookingForm(request.POST or None, patient=patient)
    if request.method == "POST" and form.is_valid():
        if "date_of_birth" in form.cleaned_data:
            patient.date_of_birth = form.cleaned_data["date_of_birth"]
            patient.save(update_fields=["date_of_birth"])
        doctor, day = form.cleaned_data["doctor"], form.cleaned_data["appointment_date"]
        scored = score_booking(patient, day, age_on(patient.date_of_birth, timezone.localdate()))
        result = scored["result"]
        appointment = Appointment.objects.create(
            patient=patient, doctor=doctor, appointment_date=day, consultation=recent_assessment(patient),
            inputs=scored["row"], model_name=scored["model_name"],
            risk_score=result["score"] if result else None, risk_level=result["level"] if result else "",
            factors=result["factors"] if result else [],
        )
        patient.doctors.add(doctor)   # booking creates the care relationship: the doctor can now follow this patient
        messages.success(request, f"Rendez-vous réservé avec Dr {doctor.get_full_name() or doctor.username} "
                                  f"le {appointment.appointment_date:%d/%m/%Y}.")
        if appointment.risk_level in ("high", "moderate"):
            messages.info(request, "La clinique pourra vous contacter pour confirmer votre rendez-vous.")
        return redirect("obj10_no_show:mine")
    return render(request, "obj10_no_show/book.html", {
        "form": form, "assessment": recent_assessment(patient), "today": timezone.localdate(),
    })


@patient_only
def mine(request):
    patient = request.user.patient_profile
    today = timezone.localdate()
    appointments = patient.appointments.select_related("doctor")
    upcoming = [a for a in appointments if a.is_open and a.appointment_date >= today]
    past = [a for a in reversed(list(appointments)) if a not in upcoming]
    return render(request, "obj10_no_show/mine.html", {"upcoming": upcoming, "past": past})


@patient_only
@require_POST
def cancel(request, pk):
    appointment = get_object_or_404(Appointment, pk=pk, patient=request.user.patient_profile, status__in=Appointment.OPEN)
    appointment.status = Appointment.Status.CANCELLED
    appointment.save(update_fields=["status"])
    messages.success(request, "Rendez-vous annulé.")
    return redirect("obj10_no_show:mine")


# ---------------------------------------------------------------------------------------------------------------
# Clinic side (doctor, secretary)
# ---------------------------------------------------------------------------------------------------------------
PERIODS = {
    "all": "Tous à venir",
    "week": "7 prochains jours",
    "today": "Aujourd'hui",
    "to_record": "À renseigner (passés)",
}
LEVEL_ORDER = {"high": 0, "moderate": 1, "low": 2, "": 3}


@staff_only
def agenda(request):
    """Appointments with their risk of absence. The default order is the day, then the riskiest first; `?sort=risk`
    puts the riskiest first whatever the day (the reminder list)."""
    today = timezone.localdate()
    period = request.GET.get("period", "all")
    if period not in PERIODS:
        period = "all"
    base = visible_appointments(request.user).exclude(status=Appointment.Status.CANCELLED)
    counts = {
        "all": base.filter(appointment_date__gte=today).count(),
        "week": base.filter(appointment_date__gte=today, appointment_date__lte=today + timedelta(days=7)).count(),
        "today": base.filter(appointment_date=today).count(),
        "to_record": base.filter(appointment_date__lt=today, status__in=Appointment.OPEN).count(),
    }
    qs = base
    if period == "today":
        qs = qs.filter(appointment_date=today)
    elif period == "week":
        qs = qs.filter(appointment_date__gte=today, appointment_date__lte=today + timedelta(days=7))
    elif period == "all":
        qs = qs.filter(appointment_date__gte=today)
    else:
        qs = qs.filter(appointment_date__lt=today, status__in=Appointment.OPEN)
    rows = list(qs)
    key = (lambda a: (LEVEL_ORDER[a.risk_level], -(a.risk_score or 0), a.appointment_date)) if request.GET.get("sort") == "risk" \
        else (lambda a: (a.appointment_date, LEVEL_ORDER[a.risk_level], -(a.risk_score or 0)))
    rows.sort(key=key)
    return render(request, "obj10_no_show/agenda.html", {
        "appointments": rows, "periods": [(k, l, counts[k]) for k, l in PERIODS.items()], "counts": counts, "period": period, "sort": request.GET.get("sort", ""),
        "to_remind": sum(1 for a in rows if a.needs_reminder), "today": today,
    })


@staff_only
def appointment_detail(request, pk):
    appointment = get_object_or_404(visible_appointments(request.user), pk=pk)
    today = timezone.localdate()
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "reminder":
            appointment.reminder_done = request.POST.get("reminder_done") == "1"
            appointment.note = request.POST.get("note", "").strip()[:500]
            appointment.save(update_fields=["reminder_done", "note"])
            messages.success(request, "Suivi du rappel enregistré.")
        elif action in ("confirm", "cancel") and appointment.is_open:
            appointment.status = Appointment.Status.CONFIRMED if action == "confirm" else Appointment.Status.CANCELLED
            appointment.save(update_fields=["status"])
            messages.success(request, "Rendez-vous confirmé." if action == "confirm" else "Rendez-vous annulé.")
        elif action in ("attended", "missed") and appointment.is_open:
            if appointment.appointment_date > today:
                messages.error(request, "Le résultat ne peut être renseigné qu'à partir du jour du rendez-vous.")
            else:
                appointment.status = Appointment.Status.ATTENDED if action == "attended" else Appointment.Status.MISSED
                appointment.save(update_fields=["status"])
                messages.success(request, "Résultat enregistré : il compte dans l'historique du patient.")
        else:
            messages.error(request, "Action impossible pour ce rendez-vous.")
        return redirect("obj10_no_show:appointment", pk=pk)

    medical = can_see_medical_details(request.user)
    assessment = appointment.consultation if medical else None
    followed = appointment.patient.doctors.filter(pk=request.user.pk).exists()
    return render(request, "obj10_no_show/appointment.html", {
        "appointment": appointment, "level": LEVELS.get(appointment.risk_level), "history": appointment.inputs or {},
        "medical": medical, "assessment": assessment, "followed": followed, "today": today,
        "is_doctor": getattr(request.user, "role", "") == "doctor",
    })

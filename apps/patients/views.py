from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, render

from .models import Consultation, Patient


@login_required
def history(request):
    """Doctors see their patients' consultations, patients see their own."""
    user = request.user
    if user.is_doctor:
        consultations = Consultation.objects.filter(patient__doctors=user) | Consultation.objects.filter(doctor=user)
    elif hasattr(user, "patient_profile"):
        consultations = user.patient_profile.consultations.all()
    else:
        consultations = Consultation.objects.none()
    return render(request, "core/history.html", {"consultations": consultations.distinct()[:100]})


@login_required
def patient_detail(request, pk):
    if request.user.is_doctor:
        patient = get_object_or_404(Patient, pk=pk, doctors=request.user)
    else:
        patient = get_object_or_404(Patient, pk=pk, user=request.user)
    return render(request, "core/patient_detail.html", {
        "patient": patient,
        "consultations": patient.consultations.all(),
    })


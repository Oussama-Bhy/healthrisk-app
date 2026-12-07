from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.views.decorators.http import require_http_methods
from django.db.models import Q
from datetime import datetime, timedelta

from apps.core.objectives_catalog import OBJECTIVES
from apps.ml_engine.predictor import predict_risk
from apps.patients.models import Patient, Consultation
from .models import DiabeticMeasurement, RiskAlert, DoctorMessage

OBJECTIVE = next(o for o in OBJECTIVES if o["n"] == 4)
DISEASE = "diabetes"


@login_required
def index(request):
    """Entry page of objective 4."""
    # Check if user is a patient or doctor
    if hasattr(request.user, "patient_profile"):
        return patient_dashboard(request)
    elif request.user.role == "doctor":
        return doctor_dashboard(request)
    else:
        return render(request, "objectives/stub.html", {"objective": OBJECTIVE})


@login_required
def patient_dashboard(request):
    """Patient space: add measurements and view history with alerts."""
    patient = request.user.patient_profile
    measurements = patient.diabetic_measurements.all()[:10]  # Last 10
    alerts = patient.risk_alerts.filter(status="new").order_by("-created_at")
    unread_messages = patient.doctor_messages.filter(is_read=False).count()
    
    context = {
        "objective": OBJECTIVE,
        "measurements": measurements,
        "alerts": alerts,
        "has_measurements": measurements.exists(),
        "unread_messages": unread_messages,
    }
    
    return render(request, "obj04_remote_monitoring/patient_dashboard.html", context)


@login_required
@require_http_methods(["GET", "POST"])
def add_measurement(request):
    """Patient adds a new measurement."""
    patient = request.user.patient_profile
    
    if request.method == "POST":
        try:
            # Get form data
            glucose = float(request.POST.get("glucose", 0))
            blood_pressure = float(request.POST.get("blood_pressure", 0))
            bmi = float(request.POST.get("bmi", 0))
            cholesterol = float(request.POST.get("cholesterol", 0)) if request.POST.get("cholesterol") else None
            notes = request.POST.get("notes", "")
            
            # Validate
            if glucose <= 0 or blood_pressure <= 0 or bmi <= 0:
                messages.error(request, "Tous les champs doivent être positifs.")
                return redirect("obj04_remote_monitoring:patient_dashboard")
            
            # Calculate risk with ML model FIRST
            inputs = {
                "glucose": glucose,
                "blood_pressure": blood_pressure,
                "bmi": bmi,
                "pregnancies": 0,  # Not collected in monitoring
                "diabetes_pedigree": 0.5,  # Use patient's historical average
                "age": (datetime.now().date() - patient.date_of_birth).days // 365 if patient.date_of_birth else 50,
                "insulin": 0,  # Not collected in monitoring
            }
            
            result = predict_risk(DISEASE, inputs)
            current_risk = result["probability"] * 100
            
            # Save measurement with risk
            measurement = DiabeticMeasurement.objects.create(
                patient=patient,
                glucose=glucose,
                blood_pressure=blood_pressure,
                bmi=bmi,
                cholesterol=cholesterol,
                notes=notes,
                risk=current_risk  # Save the ML risk
            )
            
            # Get previous measurement (the one right before this one)
            previous_measurement = patient.diabetic_measurements.exclude(id=measurement.id).first()
            if previous_measurement:
                # Recalculate previous risk
                prev_inputs = {
                    "glucose": previous_measurement.glucose,
                    "blood_pressure": previous_measurement.blood_pressure,
                    "bmi": previous_measurement.bmi,
                    "pregnancies": 0,
                    "diabetes_pedigree": 0.5,
                    "age": inputs["age"],
                    "insulin": 0,
                }
                prev_result = predict_risk(DISEASE, prev_inputs)
                previous_risk = prev_result["probability"] * 100
                risk_increase = current_risk - previous_risk
                
                # Create alert if risk increased significantly (>10%)
                if risk_increase > 10:
                    RiskAlert.objects.create(
                        patient=patient,
                        doctor=patient.doctors.first(),  # Assign to first doctor
                        previous_risk=previous_risk,
                        current_risk=current_risk,
                        risk_increase=risk_increase,
                        measurement=measurement,
                    )
                    messages.warning(request, f"⚠️ Votre risque a augmenté de {risk_increase:.1f}%")
            
            # Save consultation record
            Consultation.objects.create(
                patient=patient,
                disease=DISEASE,
                inputs=inputs,
                probability=result["probability"],
                risk_level=result["risk_level"],
                contributions=result["contributions"],
                notes="Suivi à distance (objectif 4)",
            )
            
            messages.success(request, "Mesure enregistrée avec succès.")
            
        except (ValueError, TypeError) as e:
            messages.error(request, f"Erreur: {str(e)}")
        
        return redirect("obj04_remote_monitoring:patient_dashboard")
    
    context = {
        "objective": OBJECTIVE,
    }
    return render(request, "obj04_remote_monitoring/add_measurement.html", context)


@login_required
def patient_history(request):
    """Patient views their full measurement history with comparisons."""
    patient = request.user.patient_profile
    measurements = list(patient.diabetic_measurements.all())
    
    # Add comparison data for each measurement
    for i, measurement in enumerate(measurements):
        if i < len(measurements) - 1:  # If there's a previous measurement
            previous = measurements[i + 1]
            measurement.prev_glucose = previous.glucose
            measurement.prev_blood_pressure = previous.blood_pressure
            measurement.prev_bmi = previous.bmi
            measurement.prev_cholesterol = previous.cholesterol
            
            # Calculate changes (positive = worsening, negative = improvement)
            # For glucose, blood_pressure, BMI, cholesterol: higher is worse
            measurement.glucose_change = measurement.glucose - previous.glucose
            measurement.blood_pressure_change = measurement.blood_pressure - previous.blood_pressure
            measurement.bmi_change = measurement.bmi - previous.bmi
            measurement.cholesterol_change = (measurement.cholesterol - previous.cholesterol) if (previous.cholesterol and measurement.cholesterol) else 0
        else:
            measurement.prev_glucose = None
            measurement.prev_blood_pressure = None
            measurement.prev_bmi = None
            measurement.prev_cholesterol = None
            measurement.glucose_change = None
            measurement.blood_pressure_change = None
            measurement.bmi_change = None
            measurement.cholesterol_change = None
    
    context = {
        "objective": OBJECTIVE,
        "measurements": measurements,
        "total": patient.diabetic_measurements.count(),
    }
    return render(request, "obj04_remote_monitoring/patient_history.html", context)


@login_required
def patient_messages(request):
    """Patient views messages from their doctor."""
    patient = request.user.patient_profile
    doctor_messages = patient.doctor_messages.all()
    
    # Mark all as read
    unread = doctor_messages.filter(is_read=False)
    for msg in unread:
        msg.is_read = True
        msg.read_at = datetime.now()
        msg.save()
    
    context = {
        "objective": OBJECTIVE,
        "messages": doctor_messages,
        "total": doctor_messages.count(),
    }
    return render(request, "obj04_remote_monitoring/patient_messages.html", context)


@login_required
def doctor_dashboard(request):
    """Doctor space: view alerts for their patients."""
    if request.user.role != "doctor":
        messages.error(request, "Accès refusé.")
        return redirect("core:home")
    
    # Get all patients followed by this doctor
    patients = request.user.followed_patients.all()
    
    # Get alerts for these patients
    alerts = RiskAlert.objects.filter(
        patient__in=patients
    ).select_related("patient", "measurement").order_by("-created_at")
    
    # Filter by status if requested
    status = request.GET.get("status")
    if status in ["new", "acknowledged", "addressed"]:
        alerts = alerts.filter(status=status)
    
    context = {
        "objective": OBJECTIVE,
        "alerts": alerts,
        "total_alerts": alerts.count(),
        "new_alerts": alerts.filter(status="new").count(),
        "patients": patients,
        "current_status": status or "all",
    }
    return render(request, "obj04_remote_monitoring/doctor_dashboard.html", context)


@login_required
def alert_detail(request, alert_id):
    """View details of a specific alert."""
    alert = get_object_or_404(RiskAlert, id=alert_id)
    
    # Check permissions
    if request.user.role != "doctor" or alert.patient not in request.user.followed_patients.all():
        messages.error(request, "Accès refusé.")
        return redirect("core:home")
    
    # Mark as acknowledged
    if alert.status == "new":
        alert.status = "acknowledged"
        alert.acknowledged_at = datetime.now()
        alert.save()
    
    context = {
        "objective": OBJECTIVE,
        "alert": alert,
        "patient": alert.patient,
        "measurement": alert.measurement,
    }
    return render(request, "obj04_remote_monitoring/alert_detail.html", context)


@login_required
@require_http_methods(["POST"])
def mark_alert_addressed(request, alert_id):
    """Mark an alert as addressed."""
    alert = get_object_or_404(RiskAlert, id=alert_id)
    
    # Check permissions
    if request.user.role != "doctor" or alert.patient not in request.user.followed_patients.all():
        messages.error(request, "Accès refusé.")
        return redirect("core:home")
    
    # Update alert status
    alert.status = "addressed"
    alert.addressed_at = datetime.now()
    alert.save()
    
    messages.success(request, "Alerte marquée comme traitée.")
    return redirect("obj04_remote_monitoring:doctor_dashboard")


@login_required
@require_http_methods(["POST"])
def send_message_to_patient(request, alert_id):
    """Send message to patient (save in database)."""
    alert = get_object_or_404(RiskAlert, id=alert_id)
    
    # Check permissions
    if request.user.role != "doctor" or alert.patient not in request.user.followed_patients.all():
        messages.error(request, "Accès refusé.")
        return redirect("core:home")
    
    # Get doctor's message
    doctor_message = request.POST.get("doctor_message", "").strip()
    
    if not doctor_message:
        messages.error(request, "Le message du médecin ne peut pas être vide.")
        return redirect("obj04_remote_monitoring:alert_detail", alert_id=alert_id)
    
    # Save message to database
    DoctorMessage.objects.create(
        patient=alert.patient,
        doctor=request.user,
        alert=alert,
        message=doctor_message,
    )
    
    messages.success(request, "✅ Message envoyé au patient avec succès.")
    return redirect("obj04_remote_monitoring:alert_detail", alert_id=alert_id)

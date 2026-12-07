import json

from django.contrib.auth.decorators import login_required
from django.http import Http404, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST

from apps.patients.models import Consultation, Patient

from .features import DISEASES
from .predictor import UnknownDisease, predict_risk


def _label(disease, name):
    for f in DISEASES[disease]["features"]:
        if f["name"] == name:
            return f["label"]
    return name


@login_required
def predict_form(request, disease):
    """Generic form + result page. Objectives reuse or copy this view."""
    if disease not in DISEASES:
        raise Http404
    config = DISEASES[disease]
    result = None
    error = None
    patients = request.user.followed_patients.all() if request.user.is_doctor else None

    if request.method == "POST":
        try:
            result = predict_risk(disease, request.POST)
            result["rows"] = sorted(
                ({"label": _label(disease, k), "impact": v} for k, v in result["contributions"].items()),
                key=lambda r: -abs(r["impact"]),
            )
            patient = None
            if request.user.is_doctor and request.POST.get("patient"):
                patient = request.user.followed_patients.filter(pk=request.POST["patient"]).first()
            elif hasattr(request.user, "patient_profile"):
                patient = request.user.patient_profile
            if patient:
                Consultation.objects.create(
                    patient=patient,
                    doctor=request.user if request.user.is_doctor else None,
                    disease=disease,
                    inputs=result["inputs"],
                    probability=result["probability"],
                    risk_level=result["risk_level"],
                    contributions=result["contributions"],
                )
        except ValueError as exc:
            error = str(exc)

    return render(request, "ml_engine/predict.html", {
        "disease": disease, "config": config, "result": result, "error": error,
        "patients": patients, "posted": request.POST if request.method == "POST" else {},
    })


@login_required
@require_POST
def predict_api(request, disease):
    """JSON API: POST {"age": 50, "bmi": 31, ...} -> risk, level, contributions."""
    try:
        values = json.loads(request.body or "{}")
        return JsonResponse(predict_risk(disease, values))
    except UnknownDisease:
        return JsonResponse({"error": f"Maladie inconnue : {disease}"}, status=404)
    except (ValueError, json.JSONDecodeError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)


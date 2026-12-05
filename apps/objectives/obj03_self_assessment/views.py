from django.shortcuts import render

from apps.core.objectives_catalog import OBJECTIVES
from apps.ml_engine.features import DISEASES
from apps.ml_engine.predictor import predict_risk
from apps.patients.models import Consultation

from .advice import DISCLAIMER, DISEASE, LEVELS, PROFILE_FIELDS, URGENT_NOTE, top_factors

OBJECTIVE = next(o for o in OBJECTIVES if o["n"] == 3)


def _validate(post, features):
    """Every question must be answered. Returns (error or None)."""
    for f in features:
        raw = post.get(f["name"], "").strip()
        if raw == "":
            return "Merci de répondre à toutes les questions."
        try:
            value = float(raw)
        except ValueError:
            return f"Réponse invalide pour « {f['label']} »."
        if not f["min"] <= value <= f["max"]:
            return f"« {f['label']} » doit être entre {f['min']} et {f['max']}."
    return None


def index(request):
    """Public questionnaire. Anonymous visitors: nothing is stored.

    A logged-in patient can tick a box to add the result to their own history.
    """
    config = DISEASES[DISEASE]
    features = config["features"]
    context = {
        "objective": OBJECTIVE,
        "profile": [f for f in features if f["name"] in PROFILE_FIELDS],
        "questions": [f for f in features if f["name"] not in PROFILE_FIELDS],
        "disclaimer": DISCLAIMER,
        "urgent_note": URGENT_NOTE,
        "answers": {},
        "can_save": request.user.is_authenticated and hasattr(request.user, "patient_profile"),
    }

    if request.method == "POST":
        context["answers"] = {k: v for k, v in request.POST.items() if k != "csrfmiddlewaretoken"}
        error = _validate(request.POST, features)
        if error:
            context["error"] = error
        else:
            result = predict_risk(DISEASE, request.POST)
            level = LEVELS[result["risk_level"]]
            saved = False
            if request.POST.get("save") and context["can_save"]:
                Consultation.objects.create(
                    patient=request.user.patient_profile, disease=DISEASE, inputs=result["inputs"],
                    probability=result["probability"], risk_level=result["risk_level"],
                    contributions=result["contributions"], notes="Auto-évaluation (objectif 3)",
                )
                saved = True
            context.update({
                "result": result,
                "level": level,
                "factors": top_factors(result["contributions"], result["inputs"]),
                "percent": round(result["probability"] * 100),
                "saved": saved,
            })
    return render(request, "obj03_self_assessment/assess.html", context)

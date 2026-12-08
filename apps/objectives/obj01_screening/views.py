import math
from datetime import date
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.core.objectives_catalog import OBJECTIVES

from . import modeling
from .advice import DECISION_HELP, DISCLAIMER, KIND_TITLES, LEVELS, LIMITS, NOT_TRAINED
from .forms import DecisionForm, ScreeningForm
from .models import ScreeningEvaluation

OBJECTIVE = next(o for o in OBJECTIVES if o["n"] == 1)
KINDS = ("heart", "diabetes")


def doctor_required(view):
    """Screening is a doctor's tool: doctors and staff accounts only."""
    @wraps(view)
    @login_required
    def wrapper(request, *args, **kwargs):
        user = request.user
        if not (user.is_staff or getattr(user, "is_doctor", False)):
            raise PermissionDenied("Cet outil est réservé aux médecins.")
        return view(request, *args, **kwargs)
    return wrapper


def _clean(d):
    """JSON cannot store NaN: missing optional values become None."""
    return {k: (None if isinstance(v, float) and math.isnan(v) else v) for k, v in d.items()}


def _artifacts():
    return {k: modeling.load_artifact(k) for k in KINDS}


def _present(evaluation, artifacts):
    """Build the result blocks of the page (levels, texts, factors) from a saved evaluation."""
    blocks = []
    for kind in KINDS:
        percent = getattr(evaluation, f"{kind}_percent")
        if percent is None:
            continue
        level = getattr(evaluation, f"{kind}_level")
        art = artifacts.get(kind)
        blocks.append({"kind": kind, "title": KIND_TITLES[kind], "percent": percent, "level": level, "info": LEVELS[level],
                       "actions": LEVELS[level]["actions"][kind], "factors": evaluation.factors.get(kind, []),
                       "base_rate_percent": round(art["base_rate"] * 100, 1) if art else None})
    return blocks


@doctor_required
def index(request):
    artifacts = _artifacts()
    trained = [k for k, a in artifacts.items() if a is not None]
    context = {"objective": OBJECTIVE, "disclaimer": DISCLAIMER, "limits": LIMITS, "trained": trained,
               "not_trained": NOT_TRAINED, "artifacts": artifacts}
    if request.method == "POST" and trained:
        form = ScreeningForm(request.POST)
        if form.is_valid():
            built = form.cleaned_data["built"]
            evaluation = ScreeningEvaluation(doctor=request.user, reference=form.cleaned_data["reference"],
                                             inputs=_clean({**built["heart"], "bmi": built["bmi"]}), factors={"warnings": built["warnings"]})
            if not form.cleaned_data["diabetes_known"]:
                evaluation.inputs["diabetes_row"] = _clean(built["diabetes"]) if built["diabetes"] else None
            for kind in trained:
                row = built[kind]
                if row is None:
                    continue
                result = modeling.predict_one(artifacts[kind], row)
                setattr(evaluation, f"{kind}_percent", result["percent"])
                setattr(evaluation, f"{kind}_level", result["level"])
                evaluation.factors[kind] = result["factors"]
            evaluation.save()
            return redirect("obj01_screening:detail", pk=evaluation.pk)
    else:
        form = ScreeningForm()
    mine = ScreeningEvaluation.objects.filter(doctor=request.user)
    context.update(form=form, recent=mine[:15],
                   due=mine.filter(follow_up_date__isnull=False, follow_up_date__lte=date.today()).exclude(decision="pending")[:10])
    return render(request, "obj01_screening/screening.html", context)


@doctor_required
def detail(request, pk):
    evaluation = get_object_or_404(ScreeningEvaluation, pk=pk, doctor=request.user)   # another doctor's evaluation -> 404
    if request.method == "POST":
        decision_form = DecisionForm(request.POST)
        if decision_form.is_valid():
            evaluation.decision = decision_form.cleaned_data["decision"]
            evaluation.follow_up_date = decision_form.cleaned_data["follow_up_date"]
            evaluation.save(update_fields=["decision", "follow_up_date"])
            return redirect("obj01_screening:detail", pk=evaluation.pk)
    else:
        decision_form = DecisionForm(initial={"decision": evaluation.decision if evaluation.decision != "pending" else None,
                                              "follow_up_date": evaluation.follow_up_date})
    artifacts = _artifacts()
    return render(request, "obj01_screening/detail.html", {
        "objective": OBJECTIVE, "evaluation": evaluation, "blocks": _present(evaluation, artifacts),
        "warnings": evaluation.factors.get("warnings", []), "decision_form": decision_form, "disclaimer": DISCLAIMER,
        "decision_help": DECISION_HELP, "limits": LIMITS, "artifacts": artifacts,
        "diabetes_known": bool(evaluation.inputs.get("diabetes"))})


@doctor_required
@require_POST
def delete(request, pk):
    get_object_or_404(ScreeningEvaluation, pk=pk, doctor=request.user).delete()
    return redirect("obj01_screening:index")

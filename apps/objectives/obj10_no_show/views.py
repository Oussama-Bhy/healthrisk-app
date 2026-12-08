from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from apps.core.objectives_catalog import OBJECTIVES

from . import modeling
from .advice import DISCLAIMER, LEVELS, LIMITS, NOT_TRAINED
from .forms import AppointmentForm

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

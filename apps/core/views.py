from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from apps.ml_engine.features import DISEASES

from .objectives_catalog import OBJECTIVES


def home(request):
    return render(request, "core/home.html", {"recommended": [o for o in OBJECTIVES if o["recommended"]]})


@login_required
def dashboard(request):
    return render(request, "core/dashboard.html", {"diseases": DISEASES})

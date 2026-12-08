from django.shortcuts import render

from apps.core.objectives_catalog import ACTIVE_OBJECTIVES


def index(request):
    return render(request, "objectives/index.html", {"objectives": ACTIVE_OBJECTIVES})

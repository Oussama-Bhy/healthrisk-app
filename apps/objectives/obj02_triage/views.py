from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from apps.core.objectives_catalog import OBJECTIVES

OBJECTIVE = next(o for o in OBJECTIVES if o["n"] == 2)


@login_required
def index(request):
    """Entry page of objective 2. Replace the stub with your real screens."""
    return render(request, "objectives/stub.html", {"objective": OBJECTIVE})

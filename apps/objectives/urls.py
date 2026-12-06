from django.urls import include, path

from apps.core.objectives_catalog import OBJECTIVES

from . import views

urlpatterns = [
    path("", views.index, name="objectives_index"),
    path("screening/", include("apps.objectives.obj01_screening.urls")),
    path("triage/", include("apps.objectives.obj02_triage.urls")),
    path("self-assessment/", include("apps.objectives.obj03_self_assessment.urls")),
    path("remote-monitoring/", include("apps.objectives.obj04_remote_monitoring.urls")),
    path("exams/", include("apps.objectives.obj05_exams.urls")),
    path("skin/", include("apps.objectives.obj06_skin.urls")),
    path("prevention/", include("apps.objectives.obj07_prevention.urls")),
    path("insurance/", include("apps.objectives.obj08_insurance.urls")),
    path("followup/", include("apps.objectives.obj09_followup.urls")),
    path("no-show/", include("apps.objectives.obj10_no_show.urls")),
]

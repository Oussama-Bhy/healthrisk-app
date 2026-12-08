from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("apps.core.urls")),
    path("accounts/", include("apps.accounts.urls")),
    path("patients/", include("apps.patients.urls")),
    path("ml/", include("apps.ml_engine.urls")),
    path("objectives/", include("apps.objectives.urls")),
    path("espace/", include("apps.journey.urls")),
]

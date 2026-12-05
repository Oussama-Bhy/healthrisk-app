from django.urls import path

from . import views

app_name = "obj02_triage"

urlpatterns = [
    path("", views.index, name="index"),
]

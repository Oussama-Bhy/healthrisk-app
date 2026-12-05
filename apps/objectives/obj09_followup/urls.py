from django.urls import path

from . import views

app_name = "obj09_followup"

urlpatterns = [
    path("", views.index, name="index"),
]

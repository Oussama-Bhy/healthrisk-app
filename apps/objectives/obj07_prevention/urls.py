from django.urls import path

from . import views

app_name = "obj07_prevention"

urlpatterns = [
    path("", views.index, name="index"),
]

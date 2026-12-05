from django.urls import path

from . import views

app_name = "obj01_screening"

urlpatterns = [
    path("", views.index, name="index"),
]

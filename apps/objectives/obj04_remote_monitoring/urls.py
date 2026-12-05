from django.urls import path

from . import views

app_name = "obj04_remote_monitoring"

urlpatterns = [
    path("", views.index, name="index"),
]

from django.urls import path

from . import views

app_name = "obj03_self_assessment"

urlpatterns = [
    path("", views.index, name="index"),
]

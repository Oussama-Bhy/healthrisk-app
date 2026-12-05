from django.urls import path

from . import views

app_name = "obj05_exams"

urlpatterns = [
    path("", views.index, name="index"),
]

from django.urls import path

from . import views

app_name = "obj06_skin"

urlpatterns = [
    path("", views.index, name="index"),
]

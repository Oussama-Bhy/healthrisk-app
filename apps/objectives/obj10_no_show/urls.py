from django.urls import path

from . import views

app_name = "obj10_no_show"

urlpatterns = [
    path("", views.index, name="index"),
]

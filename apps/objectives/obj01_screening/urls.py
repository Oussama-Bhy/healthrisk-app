from django.urls import path

from . import views

app_name = "obj01_screening"

urlpatterns = [
    path("", views.index, name="index"),
    path("evaluation/<int:pk>/", views.detail, name="detail"),
    path("evaluation/<int:pk>/delete/", views.delete, name="delete"),
]

from django.urls import path

from . import views

urlpatterns = [
    path("history/", views.history, name="history"),
    path("<int:pk>/", views.patient_detail, name="patient_detail"),
]

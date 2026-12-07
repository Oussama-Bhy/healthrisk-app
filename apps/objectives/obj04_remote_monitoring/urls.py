from django.urls import path

from . import views

app_name = "obj04_remote_monitoring"

urlpatterns = [
    path("", views.index, name="index"),
    path("patient/dashboard/", views.patient_dashboard, name="patient_dashboard"),
    path("patient/add-measurement/", views.add_measurement, name="add_measurement"),
    path("patient/history/", views.patient_history, name="patient_history"),
    path("patient/messages/", views.patient_messages, name="patient_messages"),
    path("doctor/dashboard/", views.doctor_dashboard, name="doctor_dashboard"),
    path("doctor/alert/<int:alert_id>/", views.alert_detail, name="alert_detail"),
    path("doctor/alert/<int:alert_id>/mark-addressed/", views.mark_alert_addressed, name="mark_alert_addressed"),
    path("doctor/alert/<int:alert_id>/send-message/", views.send_message_to_patient, name="send_message_to_patient"),
]

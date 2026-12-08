from django.contrib import admin

from .models import Appointment


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ("appointment_date", "patient", "doctor", "status", "risk_level", "risk_score", "reminder_done")
    list_filter = ("status", "risk_level", "doctor")
    date_hierarchy = "appointment_date"

from django.contrib import admin

from .models import Consultation, Patient

admin.site.register(Patient)


@admin.register(Consultation)
class ConsultationAdmin(admin.ModelAdmin):
    list_display = ("patient", "disease", "probability", "risk_level", "created_at")
    list_filter = ("disease", "risk_level")

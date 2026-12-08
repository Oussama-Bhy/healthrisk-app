from datetime import date, datetime

from django import forms

from .data import row_from_inputs


class AppointmentForm(forms.Form):
    age = forms.IntegerField(label="Âge du patient (ans)", min_value=0, max_value=110)
    scheduled_date = forms.DateField(label="Date de la prise de rendez-vous",
                                     widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}), initial=date.today)
    booking_hour = forms.IntegerField(label="Heure de la prise de rendez-vous (0 à 23)", min_value=0, max_value=23,
                                      initial=lambda: datetime.now().hour)
    appointment_date = forms.DateField(label="Date du rendez-vous", widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}))
    prev_appts = forms.IntegerField(label="Rendez-vous précédents dans cette clinique", min_value=0, max_value=500, initial=0)
    prev_noshows = forms.IntegerField(label="Dont rendez-vous manqués", min_value=0, max_value=500, initial=0)
    pending_other = forms.IntegerField(label="Autres rendez-vous déjà réservés à venir pour ce patient", min_value=0, max_value=50, initial=0)
    hypertension = forms.BooleanField(label="Hypertension", required=False)
    diabetes = forms.BooleanField(label="Diabète", required=False)
    alcoholism = forms.BooleanField(label="Alcoolisme", required=False)
    handicap = forms.BooleanField(label="Handicap", required=False)

    def clean(self):
        cleaned = super().clean()
        if self.errors:
            return cleaned
        try:
            cleaned["row"] = row_from_inputs(
                cleaned["age"], cleaned["scheduled_date"], cleaned["appointment_date"],
                cleaned["hypertension"], cleaned["diabetes"], cleaned["alcoholism"], cleaned["handicap"],
                cleaned["prev_appts"], cleaned["prev_noshows"], cleaned["booking_hour"], cleaned["pending_other"])
        except ValueError as exc:
            raise forms.ValidationError(str(exc))
        return cleaned


# ---------------------------------------------------------------------------------------------------------------
# Patient side: booking an appointment (the history and the clinic data come from the database, not from the form)
# ---------------------------------------------------------------------------------------------------------------
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone

from .models import Appointment

MAX_DAYS_AHEAD = 90


class DoctorChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, user):
        name = user.get_full_name() or user.username
        return f"Dr {name}"


class BookingForm(forms.Form):
    doctor = DoctorChoiceField(queryset=get_user_model().objects.none(), label="Médecin", empty_label=None)
    appointment_date = forms.DateField(label="Jour du rendez-vous",
                                       widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}))
    date_of_birth = forms.DateField(label="Votre date de naissance", required=False,
                                    widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
                                    help_text="Demandée une seule fois : elle sert à calculer votre âge.")

    def __init__(self, *args, patient, **kwargs):
        super().__init__(*args, **kwargs)
        self.patient = patient
        doctors = get_user_model().objects.filter(role="doctor", is_active=True).order_by("last_name", "username")
        self.fields["doctor"].queryset = doctors
        if not self.is_bound:
            first = patient.doctors.filter(is_active=True).first() or doctors.first()
            if first:
                self.fields["doctor"].initial = first.pk
        if patient.date_of_birth:
            del self.fields["date_of_birth"]
        else:
            self.fields["date_of_birth"].required = True

    def clean_date_of_birth(self):
        dob = self.cleaned_data["date_of_birth"]
        today = timezone.localdate()
        if dob >= today or (today - dob).days > 110 * 366:
            raise forms.ValidationError("Date de naissance invalide.")
        return dob

    def clean_appointment_date(self):
        day = self.cleaned_data["appointment_date"]
        today = timezone.localdate()
        if day < today:
            raise forms.ValidationError("Choisissez un jour à partir d'aujourd'hui.")
        if day > today + timedelta(days=MAX_DAYS_AHEAD):
            raise forms.ValidationError(f"Les rendez-vous se prennent au plus {MAX_DAYS_AHEAD} jours à l'avance.")
        if day.weekday() == 6:
            raise forms.ValidationError("La clinique est fermée le dimanche.")
        return day

    def clean(self):
        cleaned = super().clean()
        doctor, day = cleaned.get("doctor"), cleaned.get("appointment_date")
        if doctor and day and Appointment.objects.filter(
                patient=self.patient, doctor=doctor, appointment_date=day, status__in=Appointment.OPEN).exists():
            raise forms.ValidationError("Vous avez déjà un rendez-vous avec ce médecin ce jour-là.")
        return cleaned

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

import re
from datetime import date, timedelta

from django import forms

from .data import bmi_from, build_rows
from .models import ScreeningEvaluation

REFERENCE_RE = re.compile(r"^[A-Za-z0-9-]{0,20}$")


class ScreeningForm(forms.Form):
    """Controlled input: every value has a plausible range, impossible combinations are refused."""

    reference = forms.CharField(label="Référence du dossier (code interne, jamais le nom)", required=False, max_length=20)
    age = forms.IntegerField(label="Âge (ans)", min_value=18, max_value=110)
    sex = forms.ChoiceField(label="Sexe", choices=[("F", "Femme"), ("M", "Homme")], widget=forms.RadioSelect)
    height_cm = forms.IntegerField(label="Taille (cm)", min_value=100, max_value=230)
    weight_kg = forms.FloatField(label="Poids (kg)", min_value=25, max_value=300)
    sys_bp = forms.IntegerField(label="Tension systolique (mmHg)", min_value=70, max_value=260)
    dia_bp = forms.IntegerField(label="Tension diastolique (mmHg)", min_value=40, max_value=150)
    tot_chol = forms.IntegerField(label="Cholestérol total (mg/dL)", min_value=80, max_value=700)
    glucose = forms.IntegerField(label="Glycémie (mg/dL), si disponible", min_value=40, max_value=600, required=False)
    heart_rate = forms.IntegerField(label="Fréquence cardiaque (/min), si disponible", min_value=35, max_value=200, required=False)
    cigs_per_day = forms.IntegerField(label="Cigarettes par jour", min_value=0, max_value=100, required=False, initial=0)
    smoker = forms.BooleanField(label="Fumeur actuel", required=False)
    hypertension = forms.BooleanField(label="Hypertension connue", required=False)
    bp_meds = forms.BooleanField(label="Traitement antihypertenseur", required=False)
    stroke = forms.BooleanField(label="Antécédent d'AVC", required=False)
    diabetes_known = forms.BooleanField(label="Diabète déjà connu", required=False)
    phys_activity = forms.BooleanField(label="Activité physique régulière (30 jours précédents)", required=False)
    heavy_alcohol = forms.BooleanField(label="Forte consommation d'alcool", required=False)

    def clean_reference(self):
        ref = (self.cleaned_data.get("reference") or "").strip()
        if not REFERENCE_RE.match(ref):
            raise forms.ValidationError("Lettres, chiffres et tirets uniquement (20 caractères maximum). N'écrivez pas le nom du patient.")
        return ref

    def clean(self):
        cleaned = super().clean()
        if self.errors:
            return cleaned
        bmi = bmi_from(cleaned["height_cm"], cleaned["weight_kg"])
        try:
            built = build_rows({
                "age": cleaned["age"], "male": cleaned["sex"] == "M", "smoker": cleaned["smoker"],
                "cigs_per_day": cleaned.get("cigs_per_day") or 0, "bp_meds": cleaned["bp_meds"], "stroke": cleaned["stroke"],
                "hypertension": cleaned["hypertension"], "diabetes_known": cleaned["diabetes_known"],
                "tot_chol": cleaned["tot_chol"], "sys_bp": cleaned["sys_bp"], "dia_bp": cleaned["dia_bp"], "bmi": bmi,
                "heart_rate": cleaned.get("heart_rate"), "glucose": cleaned.get("glucose"),
                "phys_activity": cleaned["phys_activity"], "heavy_alcohol": cleaned["heavy_alcohol"],
            })
        except ValueError as exc:
            raise forms.ValidationError(str(exc))
        built["bmi"] = bmi
        cleaned["built"] = built
        return cleaned


class DecisionForm(forms.Form):
    decision = forms.ChoiceField(label="Décision du médecin", choices=[c for c in ScreeningEvaluation.Decision.choices if c[0] != "pending"])
    follow_up_date = forms.DateField(label="Date du prochain suivi (rappel)", required=False,
                                     widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}))

    def clean_follow_up_date(self):
        d = self.cleaned_data.get("follow_up_date")
        if d and d < date.today():
            raise forms.ValidationError("La date de suivi ne peut pas être dans le passé.")
        if d and d > date.today() + timedelta(days=3 * 365):
            raise forms.ValidationError("La date de suivi est trop lointaine (3 ans maximum).")
        return d

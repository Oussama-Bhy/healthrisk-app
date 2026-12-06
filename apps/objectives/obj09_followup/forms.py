import math
from django import forms
from apps.ml_engine.features import DISEASES
from .models import Reminder

class MeasurementForm(forms.Form):
    def __init__(self, disease, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in DISEASES[disease]['features']:
            label = f["label"] + (f" ({f['unit']})" if f['unit'] else '')
            if f.get('choices'):
                self.fields[f['name']] = forms.TypedChoiceField(label=label, choices=[(str(c['value']), c['label']) for c in f['choices']], coerce=float)
            else:
                self.fields[f['name']] = forms.FloatField(label=label, min_value=f['min'], max_value=f['max'])

    def clean(self):
        values = super().clean()
        if any(isinstance(v, float) and not math.isfinite(v) for v in values.values()):
            raise forms.ValidationError('Les valeurs doivent être finies.')
        return values

class AdviceForm(forms.Form):
    advice = forms.CharField(label='Conseils validés par le médecin', widget=forms.Textarea, max_length=3000)

class ReminderForm(forms.ModelForm):
    class Meta:
        model = Reminder
        fields = ['title', 'due_at']
        labels = {'title': 'Rappel', 'due_at': 'Date et heure'}
        widgets = {'due_at': forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M')}

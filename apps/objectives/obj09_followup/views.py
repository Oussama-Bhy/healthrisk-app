import math
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from apps.ml_engine.features import DISEASES
from apps.ml_engine.predictor import predict_risk, what_if
from apps.patients.models import Consultation, Patient
from .explain import explain_shapley
from .forms import AdviceForm, MeasurementForm, ReminderForm
from .models import PredictionMetadata, Reminder, Review

DISEASE_KEYS = ('diabetes', 'heart')
ADVICE = {
    'bmi': 'Discutez d’une activité physique et d’une alimentation adaptées avec votre professionnel de santé.',
    'glucose': 'Discutez du suivi de la glycémie et de vos habitudes alimentaires avec votre médecin.',
    'blood_pressure': 'Discutez de la surveillance de votre tension et de votre consommation de sel.',
    'resting_bp': 'Discutez de la surveillance de votre tension et de votre consommation de sel.',
    'cholesterol': 'Discutez de votre bilan lipidique et de votre alimentation avec votre médecin.',
}

def patient_for(user, pk):
    qs = Patient.objects.filter(pk=pk)
    if user.is_doctor:
        qs = qs.filter(doctors=user)
    else:
        qs = qs.filter(user=user)
    return get_object_or_404(qs)

def disease_or_404(disease):
    if disease not in DISEASE_KEYS:
        raise Http404

@login_required
def index(request):
    if request.user.is_doctor:
        patients = request.user.followed_patients.all()
    else:
        patients = Patient.objects.filter(user=request.user)
    return render(request, 'obj09_followup/index.html', {'patients': patients})

@login_required
def patient_page(request, pk):
    patient = patient_for(request.user, pk)
    consultations = patient.consultations.filter(disease__in=DISEASE_KEYS).select_related('followup_review')[:100]
    return render(request, 'obj09_followup/patient.html', {'patient': patient, 'consultations': consultations, 'reminders': patient.followup_reminders.all(), 'reminder_form': ReminderForm()})

@login_required
def measurement(request, pk, disease):
    patient = patient_for(request.user, pk)
    disease_or_404(disease)
    if not request.user.is_doctor:
        raise Http404
    form = MeasurementForm(disease, request.POST or None)
    if request.method == 'POST' and form.is_valid():
        result = predict_risk(disease, form.cleaned_data)
        contributions = explain_shapley(disease, result['inputs'])
        consultation = Consultation.objects.create(patient=patient, doctor=request.user, disease=disease, inputs=result['inputs'], probability=result['probability'], risk_level=result['risk_level'], contributions=contributions)
        PredictionMetadata.objects.create(consultation=consultation, source=result['source'], dataset=(result.get('model_info') or {}).get('dataset') or '')
        return redirect('obj09_followup:detail', pk=pk, consultation_id=consultation.pk)
    return render(request, 'obj09_followup/measurement.html', {'patient': patient, 'disease_label': DISEASES[disease]['label'], 'form': form})

@login_required
def detail(request, pk, consultation_id):
    patient = patient_for(request.user, pk)
    c = get_object_or_404(patient.consultations, pk=consultation_id, disease__in=DISEASE_KEYS)
    features = {f['name']: f for f in DISEASES[c.disease]['features']}
    factors = sorted([{'name': features[k]['label'], 'effect': v} for k, v in c.contributions.items() if k in features], key=lambda x: -abs(x['effect']))
    suggestions = [ADVICE[k] for k, v in sorted(c.contributions.items(), key=lambda item: -item[1]) if k in ADVICE and v > 0][:3]
    review = Review.objects.filter(consultation=c).first()
    form = AdviceForm(request.POST or None, initial={'advice': review.advice if review else '\n'.join(suggestions)})
    if request.method == 'POST':
        if not request.user.is_doctor:
            raise Http404
        if form.is_valid():
            Review.objects.update_or_create(consultation=c, defaults={'advice': form.cleaned_data['advice'], 'reviewed_by': request.user})
            return redirect('obj09_followup:detail', pk=pk, consultation_id=c.pk)
    sim_fields = [f for f in features.values() if f['name'] in ADVICE and not f.get('choices')]
    return render(request, 'obj09_followup/detail.html', {'patient': patient, 'consultation': c, 'factors': factors, 'review': review, 'form': form, 'suggestions': suggestions, 'sim_fields': sim_fields})

@login_required
@require_POST
def simulate(request, pk, consultation_id):
    patient = patient_for(request.user, pk)
    c = get_object_or_404(patient.consultations, pk=consultation_id, disease__in=DISEASE_KEYS)
    fields = {f['name']: f for f in DISEASES[c.disease]['features'] if f['name'] in ADVICE and not f.get('choices')}
    name = request.POST.get('factor')
    try:
        value = float(request.POST.get('value', ''))
        if name not in fields or not math.isfinite(value) or not fields[name]['min'] <= value <= fields[name]['max']:
            raise ValueError
    except (ValueError, TypeError):
        return render(request, 'obj09_followup/simulation.html', {'patient': patient, 'consultation': c, 'error': 'Valeur ou facteur invalide.'}, status=400)
    result = what_if(c.disease, c.inputs, {name: value})
    return render(request, 'obj09_followup/simulation.html', {'patient': patient, 'consultation': c, 'result': result, 'factor': fields[name]['label'], 'value': value})

@login_required
@require_POST
def add_reminder(request, pk):
    patient = patient_for(request.user, pk)
    form = ReminderForm(request.POST)
    if form.is_valid():
        reminder = form.save(commit=False)
        reminder.patient = patient
        reminder.save()
        return redirect('obj09_followup:patient', pk=pk)
    return render(request, 'obj09_followup/reminder_form.html', {'patient': patient, 'form': form}, status=400)

@login_required
@require_POST
def complete_reminder(request, pk, reminder_id):
    patient = patient_for(request.user, pk)
    reminder = get_object_or_404(Reminder, patient=patient, pk=reminder_id)
    reminder.completed = not reminder.completed
    reminder.save(update_fields=['completed'])
    return redirect('obj09_followup:patient', pk=pk)




@login_required
def readmission_research(request):
    """Show evaluation only: this preliminary model is not used for patient predictions."""
    if not request.user.is_doctor:
        raise Http404
    from django.conf import settings
    import joblib
    path = settings.ML_ARTIFACTS_DIR / 'diabetes_readmission.joblib'
    artifact = joblib.load(path) if path.exists() else None
    return render(request, 'obj09_followup/readmission_research.html', {'artifact': artifact})

"""Scoring an appointment at booking time, with the patient's history read from the database."""
from datetime import date

from django.utils import timezone

from . import modeling
from .data import row_from_inputs
from .history import history_counts


def age_on(date_of_birth, today: date) -> int:
    years = today.year - date_of_birth.year - ((today.month, today.day) < (date_of_birth.month, date_of_birth.day))
    return max(0, years)


def history_for(patient, today: date, exclude_id=None) -> dict:
    rows = [{"id": a.pk, "date": a.appointment_date, "status": a.status} for a in patient.appointments.all()]
    return history_counts(rows, today, exclude_id)


def score_booking(patient, appointment_date: date, age: int, now=None, exclude_id=None) -> dict:
    """Build the model's inputs from the booking and from the database, then score them.

    The four health flags (hypertension, diabetes, alcoholism, handicap) are not known at booking time and carry almost
    no weight in the model (see the analysis notebook), so they are set to 0. Returns a dict with `row`, `history`,
    `result` (None when no model is trained) and `model_name`.
    """
    now = timezone.localtime(now or timezone.now())
    today = now.date()
    history = history_for(patient, today, exclude_id)
    row = row_from_inputs(age, today, appointment_date, 0, 0, 0, 0,
                          history["prev_appts"], history["prev_noshows"], now.hour, history["pending_other"])
    artifact = modeling.load_artifact()
    if artifact is None:
        return {"row": row, "history": history, "result": None, "model_name": ""}
    return {"row": row, "history": history, "result": modeling.predict_one(artifact, row), "model_name": artifact["model_name"]}

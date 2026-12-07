"""Loading, cleaning and feature building for objective 10 (no-show prediction).

Pure pandas/numpy: no Django import, so it can be tested and run on its own.

Dataset: Kaggle "Medical Appointment No Shows" (110,527 appointments, Vitória, Brazil, Apr-Jun 2016).
The target is the "No-show" column ("Yes" = the patient did not come).

Design rule: a feature must be KNOWN WHEN THE APPOINTMENT IS BOOKED. So we do not use
SMS_received (sent after booking, and driven by the lead time). We also leave out Neighbourhood
and Scholarship (social-welfare status): they are social proxies, and the tool must never penalise
patients for where they live or how much they earn. Gender is left out too.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

DATASET_NAME = "Medical Appointment No Shows (Kaggle)"
DATASET_ID = "NS"
# apps/objectives/obj10_no_show/data.py -> parents[3] is the repository root
DEFAULT_CSV = Path(__file__).resolve().parents[3] / "data" / "NS_no_show_appointments.csv"

TARGET = "no_show"

# The model inputs, in the order the model expects them.
FEATURES = [
    "age", "lead_days", "appt_weekday",
    "hypertension", "diabetes", "alcoholism", "handicap",
    "prev_appts", "prev_noshows",
    "book_hour", "pending_other",
]

FEATURE_LABELS = {
    "age": "âge",
    "lead_days": "délai entre la prise de rendez-vous et le rendez-vous",
    "appt_weekday": "jour de la semaine du rendez-vous",
    "hypertension": "hypertension",
    "diabetes": "diabète",
    "alcoholism": "alcoolisme",
    "handicap": "handicap",
    "prev_appts": "nombre de rendez-vous précédents",
    "prev_noshows": "rendez-vous précédents manqués",
    "book_hour": "heure de la prise de rendez-vous",
    "pending_other": "autres rendez-vous déjà réservés à venir",
}

WEEKDAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]

RAW_COLUMNS = [
    "PatientId", "AppointmentID", "Gender", "ScheduledDay", "AppointmentDay", "Age",
    "Neighbourhood", "Scholarship", "Hipertension", "Diabetes", "Alcoholism", "Handcap",
    "SMS_received", "No-show",
]


def load_raw(path=None) -> pd.DataFrame:
    """Read the Kaggle CSV. Raises FileNotFoundError with a helpful message if it is missing."""
    path = Path(path) if path else DEFAULT_CSV
    if not path.exists():
        raise FileNotFoundError(
            f"Dataset not found: {path}\n"
            "Download 'Medical Appointment No Shows' from Kaggle "
            "(https://www.kaggle.com/joniarroba/noshowappointments), unzip it and save the CSV as "
            "data/NS_no_show_appointments.csv (it is git-ignored)."
        )
    df = pd.read_csv(path)
    missing = [c for c in RAW_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Unexpected CSV: missing columns {missing}")
    return df


def clean(df: pd.DataFrame):
    """Return (clean dataframe, report). The report counts every row removed and why."""
    n0 = len(df)
    out = pd.DataFrame({
        "patient": df["PatientId"].round().astype("int64"),
        "age": pd.to_numeric(df["Age"], errors="coerce"),
        "hypertension": df["Hipertension"].astype(int),
        "diabetes": df["Diabetes"].astype(int),
        "alcoholism": df["Alcoholism"].astype(int),
        # Handcap is 0..4 in the file although it is described as yes/no: we keep "any handicap".
        "handicap": (df["Handcap"].astype(int) > 0).astype(int),
        TARGET: (df["No-show"].astype(str).str.strip().str.lower() == "yes").astype(int),
    })
    sched = pd.to_datetime(df["ScheduledDay"], utc=True, errors="coerce")
    appt = pd.to_datetime(df["AppointmentDay"], utc=True, errors="coerce")
    out["sched_ts"] = sched.dt.tz_localize(None)
    out["book_hour"] = out["sched_ts"].dt.hour
    out["sched_date"] = out["sched_ts"].dt.normalize()
    out["appt_date"] = appt.dt.tz_localize(None).dt.normalize()
    out["lead_days"] = (out["appt_date"] - out["sched_date"]).dt.days
    out["appt_weekday"] = out["appt_date"].dt.dayofweek

    report = {"rows_raw": n0}
    bad_date = out["sched_date"].isna() | out["appt_date"].isna()
    report["dropped_bad_date"] = int(bad_date.sum())
    out = out[~bad_date]
    neg = out["lead_days"] < 0
    report["dropped_appointment_before_booking"] = int(neg.sum())
    out = out[~neg]
    bad_age = out["age"].isna() | (out["age"] < 0) | (out["age"] > 110)
    report["dropped_invalid_age"] = int(bad_age.sum())
    out = out[~bad_age]
    out = out.reset_index(drop=True)
    out["age"] = out["age"].astype(int)
    out["lead_days"] = out["lead_days"].astype(int)
    out["book_hour"] = out["book_hour"].astype(int)
    report["rows_clean"] = len(out)
    report["patients"] = int(out["patient"].nunique())
    report["no_show_rate"] = round(float(out[TARGET].mean()), 4)
    return out, report


def add_history(df: pd.DataFrame) -> pd.DataFrame:
    """Add features about the patient's OTHER appointments, using only what was known when this one was booked.

    - prev_appts / prev_noshows: earlier appointments whose DAY had already passed at booking time
      (so their outcome is known).
    - pending_other: other appointments the patient had already booked (earlier) and that are still to come.

    No future information is used. Caveat: the file only covers about six weeks of appointments, so the
    history is truncated; in a real clinic the full history would be available.
    """
    df = df.copy()
    df["row_id"] = np.arange(len(df))
    left = df[["row_id", "patient", "sched_ts", "sched_date", "appt_date"]]
    right = df[["row_id", "patient", "sched_ts", "appt_date", TARGET]].rename(
        columns={"row_id": "row_o", "sched_ts": "sched_ts_o", "appt_date": "appt_o"})
    pairs = left.merge(right, on="patient")
    pairs = pairs[pairs["row_id"] != pairs["row_o"]]
    past = pairs[pairs["appt_o"] < pairs["sched_date"]]
    agg = past.groupby("row_id")[TARGET].agg(prev_appts="size", prev_noshows="sum")
    pend = pairs[(pairs["sched_ts_o"] < pairs["sched_ts"]) & (pairs["appt_o"] >= pairs["sched_date"])
                 & (pairs["appt_o"] != pairs["appt_date"])].groupby("row_id").size().rename("pending_other")
    df = df.join(agg, on="row_id").join(pend, on="row_id")
    for c in ("prev_appts", "prev_noshows", "pending_other"):
        df[c] = df[c].fillna(0).astype(int)
    return df.drop(columns="row_id")


def build_dataset(path=None):
    """Full pipeline. Returns (X, y, groups, info). `groups` are patient ids (use them to split)."""
    raw = load_raw(path)
    df, report = clean(raw)
    df = add_history(df)
    X = df[FEATURES].astype(float)
    y = df[TARGET].astype(int)
    groups = df["patient"]
    info = dict(report, features=FEATURES, dataset=DATASET_NAME, id=DATASET_ID)
    return X, y, groups, info


def row_from_inputs(age, scheduled_date, appointment_date, hypertension=0, diabetes=0,
                    alcoholism=0, handicap=0, prev_appts=0, prev_noshows=0,
                    booking_hour=9, pending_other=0) -> dict:
    """Turn what a receptionist types into the model's feature dictionary."""
    lead = (appointment_date - scheduled_date).days
    if lead < 0:
        raise ValueError("Le rendez-vous ne peut pas être avant la date de prise de rendez-vous.")
    if not 0 <= booking_hour <= 23:
        raise ValueError("L'heure de prise de rendez-vous doit être entre 0 et 23.")
    if prev_noshows > prev_appts:
        raise ValueError("Le nombre de rendez-vous manqués dépasse le nombre de rendez-vous.")
    return {
        "age": float(age),
        "lead_days": float(lead),
        "appt_weekday": float(appointment_date.weekday()),
        "hypertension": float(bool(hypertension)),
        "diabetes": float(bool(diabetes)),
        "alcoholism": float(bool(alcoholism)),
        "handicap": float(bool(handicap)),
        "prev_appts": float(prev_appts),
        "prev_noshows": float(prev_noshows),
        "book_hour": float(booking_hour),
        "pending_other": float(pending_other),
    }

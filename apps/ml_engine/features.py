"""Input schema of each disease: what the forms ask and what the model receives.

To add a disease: add an entry here, then either train a model with
`python manage.py train_baseline` or rely on the heuristic fallback.

`weight` is only used by the fallback heuristic (positive = raises risk).
`default` is the reference value (a typical healthy value). It fills missing
inputs and is the baseline of the "what changes the risk" explanation.
`modifiable` marks factors a patient can act on (BMI yes, age no): objective 9
only gives advice on those.
"""

DISEASES = {
    "diabetes": {
        "label": "Diabète",
        "features": [
            {"name": "age", "label": "Âge", "unit": "ans", "min": 18, "max": 100, "default": 35, "weight": 1.2, "modifiable": False},
            {"name": "bmi", "label": "IMC", "unit": "kg/m²", "min": 15, "max": 50, "default": 23, "weight": 2.2, "modifiable": True},
            {"name": "glucose", "label": "Glycémie à jeun", "unit": "mg/dL", "min": 60, "max": 300, "default": 90, "weight": 4.5, "modifiable": True},
            {"name": "blood_pressure", "label": "Tension diastolique", "unit": "mmHg", "min": 40, "max": 130, "default": 75, "weight": 1.3, "modifiable": True},
            {"name": "family_history", "label": "Antécédents familiaux (0 = non, 1 = oui)", "unit": "", "min": 0, "max": 1, "default": 0, "weight": 1.0, "modifiable": False},
        ],
    },
    "heart": {
        "label": "Maladie cardiaque",
        "features": [
            {"name": "age", "label": "Âge", "unit": "ans", "min": 18, "max": 100, "default": 40, "weight": 2.0, "modifiable": False},
            {"name": "sex", "label": "Sexe (0 = femme, 1 = homme)", "unit": "", "min": 0, "max": 1, "default": 0, "weight": 0.8, "modifiable": False},
            {"name": "resting_bp", "label": "Tension systolique au repos", "unit": "mmHg", "min": 90, "max": 200, "default": 120, "weight": 2.5, "modifiable": True},
            {"name": "cholesterol", "label": "Cholestérol", "unit": "mg/dL", "min": 100, "max": 400, "default": 180, "weight": 2.5, "modifiable": True},
            {"name": "max_heart_rate", "label": "Fréquence cardiaque max", "unit": "bpm", "min": 70, "max": 210, "default": 170, "weight": -2.2, "modifiable": True},
        ],
    },
    "kidney": {
        "label": "Maladie rénale",
        "features": [
            {"name": "age", "label": "Âge", "unit": "ans", "min": 18, "max": 100, "default": 40, "weight": 1.5, "modifiable": False},
            {"name": "blood_pressure", "label": "Tension systolique", "unit": "mmHg", "min": 90, "max": 200, "default": 120, "weight": 2.2, "modifiable": True},
            {"name": "serum_creatinine", "label": "Créatinine sérique", "unit": "mg/dL", "min": 0.4, "max": 10, "default": 0.9, "weight": 5.0, "modifiable": False},
            {"name": "hemoglobin", "label": "Hémoglobine", "unit": "g/dL", "min": 5, "max": 18, "default": 14, "weight": -2.5, "modifiable": False},
            {"name": "albumin", "label": "Albumine (0 à 5)", "unit": "", "min": 0, "max": 5, "default": 0, "weight": 2.2, "modifiable": False},
        ],
    },
}


def feature_names(disease):
    return [f["name"] for f in DISEASES[disease]["features"]]


def defaults(disease):
    return {f["name"]: f["default"] for f in DISEASES[disease]["features"]}

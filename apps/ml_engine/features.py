"""Input schema of each disease: what the forms ask and what the model receives.

The columns of `diabetes` and `heart` come from two datasets of the article
(Mahajan et al., 2024): D9 (Pima diabetes) and D1 (Heart Disease, Comprehensive).
See `datasets.py` for how raw CSV columns map to these names, and `data/README.md`.

`weight` is only used by the fallback heuristic (positive = raises risk).
`default` is the reference value (a typical healthy value). It fills missing
inputs and is the baseline of the "what changes the risk" explanation.
`modifiable` marks factors a patient can act on (BMI yes, age no): objective 9
only gives advice on those.
`choices` (optional) turns the input into a drop-down.
"""

YES_NO = [{"value": 0, "label": "Non"}, {"value": 1, "label": "Oui"}]

DISEASES = {
    # ---- D9: Pima Indians diabetes (768 rows, target = Outcome) -------------
    "diabetes": {
        "label": "Diabète",
        "dataset": "D9",
        "features": [
            {"name": "pregnancies", "label": "Nombre de grossesses (0 pour un homme)", "unit": "", "min": 0, "max": 17, "default": 1, "weight": 1.0, "modifiable": False},
            {"name": "glucose", "label": "Glycémie (test de tolérance au glucose)", "unit": "mg/dL", "min": 40, "max": 250, "default": 95, "weight": 4.5, "modifiable": True},
            {"name": "blood_pressure", "label": "Tension diastolique", "unit": "mmHg", "min": 20, "max": 130, "default": 70, "weight": 0.8, "modifiable": True},
            {"name": "insulin", "label": "Insuline sérique à 2 h", "unit": "µU/mL", "min": 10, "max": 850, "default": 80, "weight": 1.0, "modifiable": False},
            {"name": "bmi", "label": "IMC", "unit": "kg/m²", "min": 15, "max": 70, "default": 23, "weight": 2.2, "modifiable": True},
            {"name": "diabetes_pedigree", "label": "Score d'hérédité du diabète", "unit": "", "min": 0.05, "max": 2.5, "default": 0.25, "weight": 1.0, "modifiable": False},
            {"name": "age", "label": "Âge", "unit": "ans", "min": 18, "max": 90, "default": 30, "weight": 1.5, "modifiable": False},
        ],
    },
    # ---- D1: Heart Disease Dataset (Comprehensive) (1190 rows, 11 features) --
    "heart": {
        "label": "Maladie cardiaque",
        "dataset": "D1",
        "features": [
            {"name": "age", "label": "Âge", "unit": "ans", "min": 18, "max": 100, "default": 40, "weight": 2.0, "modifiable": False},
            {"name": "sex", "label": "Sexe", "unit": "", "min": 0, "max": 1, "default": 0, "weight": 0.9, "modifiable": False,
             "choices": [{"value": 0, "label": "Femme"}, {"value": 1, "label": "Homme"}]},
            {"name": "chest_pain_type", "label": "Douleur thoracique", "unit": "", "min": 1, "max": 4, "default": 3, "weight": 1.5, "modifiable": False,
             "choices": [{"value": 1, "label": "Angine typique"}, {"value": 2, "label": "Angine atypique"},
                         {"value": 3, "label": "Douleur non angineuse"}, {"value": 4, "label": "Asymptomatique"}]},
            {"name": "resting_bp", "label": "Tension systolique au repos", "unit": "mmHg", "min": 80, "max": 200, "default": 120, "weight": 1.8, "modifiable": True},
            {"name": "cholesterol", "label": "Cholestérol", "unit": "mg/dL", "min": 80, "max": 650, "default": 200, "weight": 1.5, "modifiable": True},
            {"name": "fasting_blood_sugar", "label": "Glycémie à jeun > 120 mg/dL", "unit": "", "min": 0, "max": 1, "default": 0, "weight": 0.7, "modifiable": True,
             "choices": YES_NO},
            {"name": "resting_ecg", "label": "ECG au repos", "unit": "", "min": 0, "max": 2, "default": 0, "weight": 0.8, "modifiable": False,
             "choices": [{"value": 0, "label": "Normal"}, {"value": 1, "label": "Anomalie de l'onde ST-T"},
                         {"value": 2, "label": "Hypertrophie ventriculaire gauche"}]},
            {"name": "max_heart_rate", "label": "Fréquence cardiaque maximale atteinte", "unit": "bpm", "min": 60, "max": 210, "default": 160, "weight": -2.0, "modifiable": True},
            {"name": "exercise_angina", "label": "Angine à l'effort", "unit": "", "min": 0, "max": 1, "default": 0, "weight": 1.8, "modifiable": False,
             "choices": YES_NO},
            {"name": "oldpeak", "label": "Dépression du segment ST (oldpeak)", "unit": "", "min": -3, "max": 7, "default": 0, "weight": 2.0, "modifiable": False},
            {"name": "st_slope", "label": "Pente du segment ST", "unit": "", "min": 0, "max": 3, "default": 1, "weight": 1.5, "modifiable": False,
             "choices": [{"value": 0, "label": "Non renseignée (0)"}, {"value": 1, "label": "Ascendante"},
                         {"value": 2, "label": "Plate"}, {"value": 3, "label": "Descendante"}]},
        ],
    },
    # ---- D8: Early stage diabetes risk (UCI, 520 rows -> 251 after duplicates, 14 symptoms) ----
    # Objective 3 (public self-assessment): symptoms the person declares, no lab result.
    # AGE AND SEX ARE DELIBERATELY NOT USED. In D8, 88% of the unique female rows are positive
    # (58% for men): a sampling artifact. A model trained with sex answered "82% risk" to a woman
    # with NO symptom, and age gave erratic scores (34% at 35 years, 11% at 50, 61% at 65, still
    # with no symptom). A guard test (test_symptoms_model_ignores_age_and_sex) keeps it that way.
    "diabetes_symptoms": {
        "label": "Diabète (symptômes déclarés)",
        "dataset": "D8",
        "features": [
            {"name": "polyuria", "label": "Urinez-vous beaucoup plus que d'habitude ?", "unit": "", "min": 0, "max": 1, "default": 0, "weight": 1.8, "modifiable": False, "choices": YES_NO},
            {"name": "polydipsia", "label": "Avez-vous très soif en permanence ?", "unit": "", "min": 0, "max": 1, "default": 0, "weight": 1.8, "modifiable": False, "choices": YES_NO},
            {"name": "sudden_weight_loss", "label": "Avez-vous perdu du poids rapidement sans le chercher ?", "unit": "", "min": 0, "max": 1, "default": 0, "weight": 1.2, "modifiable": False, "choices": YES_NO},
            {"name": "weakness", "label": "Vous sentez-vous anormalement faible ou fatigué ?", "unit": "", "min": 0, "max": 1, "default": 0, "weight": 0.5, "modifiable": False, "choices": YES_NO},
            {"name": "polyphagia", "label": "Avez-vous une faim excessive ?", "unit": "", "min": 0, "max": 1, "default": 0, "weight": 0.8, "modifiable": False, "choices": YES_NO},
            {"name": "genital_thrush", "label": "Avez-vous des mycoses génitales à répétition ?", "unit": "", "min": 0, "max": 1, "default": 0, "weight": 0.6, "modifiable": False, "choices": YES_NO},
            {"name": "visual_blurring", "label": "Votre vision est-elle floue ?", "unit": "", "min": 0, "max": 1, "default": 0, "weight": 0.7, "modifiable": False, "choices": YES_NO},
            {"name": "itching", "label": "Avez-vous des démangeaisons ?", "unit": "", "min": 0, "max": 1, "default": 0, "weight": 0.0, "modifiable": False, "choices": YES_NO},
            {"name": "irritability", "label": "Êtes-vous plus irritable que d'habitude ?", "unit": "", "min": 0, "max": 1, "default": 0, "weight": 0.8, "modifiable": False, "choices": YES_NO},
            {"name": "delayed_healing", "label": "Vos plaies cicatrisent-elles lentement ?", "unit": "", "min": 0, "max": 1, "default": 0, "weight": 0.3, "modifiable": False, "choices": YES_NO},
            {"name": "partial_paresis", "label": "Avez-vous une faiblesse partielle d'un membre (difficulté à le bouger) ?", "unit": "", "min": 0, "max": 1, "default": 0, "weight": 1.1, "modifiable": False, "choices": YES_NO},
            {"name": "muscle_stiffness", "label": "Avez-vous des raideurs musculaires ?", "unit": "", "min": 0, "max": 1, "default": 0, "weight": 0.3, "modifiable": False, "choices": YES_NO},
            {"name": "alopecia", "label": "Perdez-vous vos cheveux ou vos poils ?", "unit": "", "min": 0, "max": 1, "default": 0, "weight": 0.0, "modifiable": False, "choices": YES_NO},
            {"name": "obesity", "label": "Êtes-vous en situation d'obésité ?", "unit": "", "min": 0, "max": 1, "default": 0, "weight": 0.6, "modifiable": True, "choices": YES_NO},
        ],
    },
    # ---- No dataset chosen yet (objective 1 may take D13): demo heuristic only ----
    "kidney": {
        "label": "Maladie rénale",
        "dataset": None,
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

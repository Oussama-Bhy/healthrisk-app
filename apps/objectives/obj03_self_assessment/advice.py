"""Plain-language texts of the self-assessment. Nothing here is a diagnosis.

Edit the wording here (not in the view) so a doctor can review it in one place.
"""

DISEASE = "diabetes_symptoms"
PROFILE_FIELDS = ("age", "gender")  # asked first; every other feature is a yes/no symptom

SHORT_LABELS = {
    "polyuria": "Urines très fréquentes",
    "polydipsia": "Soif intense",
    "sudden_weight_loss": "Perte de poids rapide",
    "weakness": "Faiblesse ou fatigue",
    "polyphagia": "Faim excessive",
    "genital_thrush": "Mycoses à répétition",
    "visual_blurring": "Vision floue",
    "itching": "Démangeaisons",
    "irritability": "Irritabilité",
    "delayed_healing": "Cicatrisation lente",
    "partial_paresis": "Faiblesse partielle d'un membre",
    "muscle_stiffness": "Raideurs musculaires",
    "alopecia": "Perte de cheveux",
    "obesity": "Obésité",
    "age": "Âge",
    "gender": "Sexe",
}

LEVELS = {
    "low": {
        "title": "Risque faible",
        "summary": "Vos réponses ne correspondent pas aux signes les plus fréquents du diabète.",
        "actions": [
            "Gardez une activité physique régulière et une alimentation équilibrée.",
            "Parlez-en à votre médecin lors de votre prochain bilan de santé, surtout si un proche est diabétique.",
            "Refaites ce questionnaire si de nouveaux symptômes apparaissent.",
        ],
    },
    "moderate": {
        "title": "Risque modéré",
        "summary": "Certaines de vos réponses sont associées au diabète. Cela ne veut pas dire que vous êtes diabétique.",
        "actions": [
            "Prenez rendez-vous avec votre médecin dans les prochaines semaines.",
            "Demandez-lui si une prise de sang (glycémie à jeun ou HbA1c) est utile dans votre cas.",
            "Notez depuis quand les symptômes sont présents, cela aidera le médecin.",
        ],
    },
    "high": {
        "title": "Risque élevé",
        "summary": "Plusieurs de vos réponses correspondent à des signes fréquents du diabète. Seul un examen médical peut le confirmer.",
        "actions": [
            "Consultez un médecin rapidement pour faire contrôler votre glycémie.",
            "Ne commencez ni ne changez aucun traitement par vous-même.",
            "Apportez la liste de vos symptômes et de vos traitements en cours.",
        ],
    },
}

URGENT_NOTE = (
    "Si vous avez une soif intense avec des vomissements, des douleurs au ventre, une respiration "
    "rapide ou de la confusion, ne passez pas par ce questionnaire : appelez les urgences."
)

DISCLAIMER = "Ce questionnaire ne pose pas de diagnostic et ne remplace pas un avis médical."


def top_factors(contributions, inputs, limit=4):
    """Answers that push the risk up the most, in plain words (only 'yes' answers and age)."""
    rows = []
    for name, impact in contributions.items():
        if impact <= 0.005 or name == "gender":
            continue
        if name != "age" and inputs.get(name) != 1:
            continue
        rows.append((impact, SHORT_LABELS.get(name, name)))
    rows.sort(reverse=True)
    return [label for _, label in rows[:limit]]

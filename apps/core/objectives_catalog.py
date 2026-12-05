"""Single source of truth for the 9 objectives of the PDF.

`slug` is the URL segment, `app` the Django app that owns the code.
Each teammate edits ONLY their own objective app.
"""

OBJECTIVES = [
    {"n": 1, "slug": "screening", "app": "obj01_screening", "recommended": True,
     "title": "Dépistage précoce en médecine générale",
     "summary": "Le médecin saisit tension, glycémie, IMC et âge et obtient un score de risque cœur, diabète et rein.",
     "users": "Médecins généralistes", "datasets": "D3, D9, D13"},
    {"n": 2, "slug": "triage", "app": "obj02_triage", "recommended": False,
     "title": "Priorisation des patients aux urgences",
     "summary": "Outil de tri qui ordonne la file d'attente selon le risque prédit.",
     "users": "Infirmiers d'accueil", "datasets": ""},
    {"n": 3, "slug": "self-assessment", "app": "obj03_self_assessment", "recommended": True,
     "title": "Auto-évaluation du risque",
     "summary": "Questionnaire simple pour le grand public : niveau de risque faible, modéré ou élevé. Ne pose pas de diagnostic.",
     "users": "Grand public", "datasets": "D8"},
    {"n": 4, "slug": "remote-monitoring", "app": "obj04_remote_monitoring", "recommended": True,
     "title": "Suivi à distance des patients diabétiques",
     "summary": "Analyse des mesures régulières du patient et alerte du médecin quand le risque augmente.",
     "users": "Patients diabétiques et médecins", "datasets": "D11, D12, D13"},
    {"n": 5, "slug": "exams", "app": "obj05_exams", "recommended": False,
     "title": "Aide à la décision pour les examens complémentaires",
     "summary": "Indique si un examen approfondi (échographie, bilan hépatique, scanner) est justifié.",
     "users": "Médecins hospitaliers", "datasets": "D5, D6"},
    {"n": 6, "slug": "skin", "app": "obj06_skin", "recommended": False,
     "title": "Pré-analyse des lésions de la peau",
     "summary": "Pré-classement des lésions selon leur gravité, à partir des métadonnées cliniques uniquement.",
     "users": "Dermatologues", "datasets": "D15, D16"},
    {"n": 7, "slug": "prevention", "app": "obj07_prevention", "recommended": False,
     "title": "Campagnes de prévention ciblées",
     "summary": "Tableau de bord épidémiologique : prédictions anonymisées agrégées par région ou profil.",
     "users": "Ministère de la Santé, ONG", "datasets": ""},
    {"n": 8, "slug": "insurance", "app": "obj08_insurance", "recommended": False,
     "title": "Programmes de prévention pour les assurances santé",
     "summary": "Accompagnement préventif des adhérents à risque. Ne jamais utiliser pour augmenter les tarifs.",
     "users": "Assurances santé", "datasets": ""},
    {"n": 9, "slug": "followup", "app": "obj09_followup", "recommended": True,
     "title": "Suivi personnalisé du risque",
     "summary": "Score de stacking à chaque consultation, explication SHAP, conseils ciblés et simulation « et si… ? ».",
     "users": "Patients chroniques et médecins", "datasets": "D9 (diabète) + D1 (cœur)"},
]

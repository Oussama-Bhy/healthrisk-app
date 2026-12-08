"""Single source of truth for the objectives (the 9 of the PDF plus objective 10).

`slug` is the URL segment, `app` the Django app that owns the code.
Each teammate edits ONLY their own objective app.

`active` says whether the objective is shown in the site (catalogue, home page). Objectives with `active: False` belong
to other groups and are NOT part of this project: they stay in the list because every objective app looks itself up here
(`next(o for o in OBJECTIVES if o["n"] == N)`), and their URLs still answer with the placeholder page. To show one again,
set `active` to True.
"""

OBJECTIVES = [
    {"n": 1, "slug": "screening", "app": "obj01_screening", "recommended": True, "active": True,
     "title": "Dépistage précoce en médecine générale",
     "summary": "Le médecin saisit tension, cholestérol, IMC, âge et habitudes et obtient un niveau de risque cœur et diabète, avec les facteurs en cause et une aide à la décision.",
     "users": "Médecins généralistes", "datasets": "Framingham, CDC Diabetes Health Indicators (hors article)"},
    {"n": 2, "slug": "triage", "app": "obj02_triage", "recommended": False, "active": False,
     "title": "Priorisation des patients aux urgences",
     "summary": "Outil de tri qui ordonne la file d'attente selon le risque prédit.",
     "users": "Infirmiers d'accueil", "datasets": ""},
    {"n": 3, "slug": "self-assessment", "app": "obj03_self_assessment", "recommended": True, "active": True,
     "title": "Auto-évaluation du risque",
     "summary": "Questionnaire simple pour le grand public : niveau de risque faible, modéré ou élevé. Ne pose pas de diagnostic.",
     "users": "Grand public", "datasets": "D8"},
    {"n": 4, "slug": "remote-monitoring", "app": "obj04_remote_monitoring", "recommended": True, "active": True,
     "title": "Suivi à distance des patients diabétiques",
     "summary": "Analyse des mesures régulières du patient et alerte du médecin quand le risque augmente.",
     "users": "Patients diabétiques et médecins", "datasets": "D11, D12, D13"},
    {"n": 5, "slug": "exams", "app": "obj05_exams", "recommended": False, "active": False,
     "title": "Aide à la décision pour les examens complémentaires",
     "summary": "Indique si un examen approfondi (échographie, bilan hépatique, scanner) est justifié.",
     "users": "Médecins hospitaliers", "datasets": "D5, D6"},
    {"n": 6, "slug": "skin", "app": "obj06_skin", "recommended": False, "active": False,
     "title": "Pré-analyse des lésions de la peau",
     "summary": "Pré-classement des lésions selon leur gravité, à partir des métadonnées cliniques uniquement.",
     "users": "Dermatologues", "datasets": "D15, D16"},
    {"n": 7, "slug": "prevention", "app": "obj07_prevention", "recommended": False, "active": False,
     "title": "Campagnes de prévention ciblées",
     "summary": "Tableau de bord épidémiologique : prédictions anonymisées agrégées par région ou profil.",
     "users": "Ministère de la Santé, ONG", "datasets": ""},
    {"n": 8, "slug": "insurance", "app": "obj08_insurance", "recommended": False, "active": False,
     "title": "Programmes de prévention pour les assurances santé",
     "summary": "Accompagnement préventif des adhérents à risque. Ne jamais utiliser pour augmenter les tarifs.",
     "users": "Assurances santé", "datasets": ""},
    {"n": 9, "slug": "followup", "app": "obj09_followup", "recommended": True, "active": True,
     "title": "Suivi personnalisé du risque",
     "summary": "Score de stacking à chaque consultation, explication SHAP, conseils ciblés et simulation « et si… ? ».",
     "users": "Patients chroniques et médecins", "datasets": "D9 (diabète) + D1 (cœur)"},
    {"n": 10, "slug": "no-show", "app": "obj10_no_show", "recommended": True, "active": True,
     "title": "Prédiction des rendez-vous manqués",
     "summary": "Estime à la prise de rendez-vous le risque d'absence pour envoyer un rappel en priorité. Jamais pour refuser un patient.",
     "users": "Patients (prise de rendez-vous), secrétariat et médecins", "datasets": "Kaggle Medical Appointment No Shows (hors article)"},
]


ACTIVE_OBJECTIVES = [o for o in OBJECTIVES if o["active"]]

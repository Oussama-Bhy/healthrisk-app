# Objective 2: Priorisation des patients aux urgences

Outil de tri qui ordonne la file d'attente selon le risque prédit.

- **Users:** Infirmiers d'accueil
- **Datasets:** n/a
- **Owner:** _write your name here_
- **Branch:** `feature/obj02-triage`

## What you can use
- `apps.ml_engine.predictor.predict_risk(disease, values)` for a risk score, level and explanation
- `apps.ml_engine.predictor.what_if(...)` for "what if" simulations
- `apps.patients.models.Patient` / `Consultation` for stored history
- `templates/base.html` for the shared layout

## Rules
Only edit files inside this folder (plus a template folder named `templates/obj02_triage/` if needed).
If you must change shared code (ml_engine, patients, core), open a pull request and tell the team.

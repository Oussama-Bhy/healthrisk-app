# Objective 7: Campagnes de prévention ciblées

Tableau de bord épidémiologique : prédictions anonymisées agrégées par région ou profil.

- **Users:** Ministère de la Santé, ONG
- **Datasets:** n/a
- **Owner:** _write your name here_
- **Branch:** `feature/obj07-prevention`

## What you can use
- `apps.ml_engine.predictor.predict_risk(disease, values)` for a risk score, level and explanation
- `apps.ml_engine.predictor.what_if(...)` for "what if" simulations
- `apps.patients.models.Patient` / `Consultation` for stored history
- `templates/base.html` for the shared layout

## Rules
Only edit files inside this folder (plus a template folder named `templates/obj07_prevention/` if needed).
If you must change shared code (ml_engine, patients, core), open a pull request and tell the team.

# Objective 5: Aide à la décision pour les examens complémentaires

Indique si un examen approfondi (échographie, bilan hépatique, scanner) est justifié.

- **Users:** Médecins hospitaliers
- **Datasets:** D5, D6
- **Owner:** _write your name here_
- **Branch:** `feature/obj05-exams`

## What you can use
- `apps.ml_engine.predictor.predict_risk(disease, values)` for a risk score, level and explanation
- `apps.ml_engine.predictor.what_if(...)` for "what if" simulations
- `apps.patients.models.Patient` / `Consultation` for stored history
- `templates/base.html` for the shared layout

## Rules
Only edit files inside this folder (plus a template folder named `templates/obj05_exams/` if needed).
If you must change shared code (ml_engine, patients, core), open a pull request and tell the team.

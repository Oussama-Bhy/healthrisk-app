# Objective 1: Dépistage précoce en médecine générale

Le médecin saisit tension, glycémie, IMC et âge et obtient un score de risque cœur, diabète et rein.

- **Users:** Médecins généralistes
- **Datasets:** D3, D9, D13
- **Owner:** _write your name here_
- **Branch:** `feature/obj01-screening`

## What you can use
- `apps.ml_engine.predictor.predict_risk(disease, values)` for a risk score, level and explanation
- `apps.ml_engine.predictor.what_if(...)` for "what if" simulations
- `apps.patients.models.Patient` / `Consultation` for stored history
- `templates/base.html` for the shared layout

## Rules
Only edit files inside this folder (plus a template folder named `templates/obj01_screening/` if needed).
If you must change shared code (ml_engine, patients, core), open a pull request and tell the team.

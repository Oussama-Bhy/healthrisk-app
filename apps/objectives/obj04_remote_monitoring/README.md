# Objective 4: Suivi à distance des patients diabétiques

Analyse des mesures régulières du patient et alerte du médecin quand le risque augmente.

- **Users:** Patients diabétiques et médecins
- **Datasets:** D11, D12, D13
- **Owner:** _write your name here_
- **Branch:** `feature/obj04-remote-monitoring`

## What you can use
- `apps.ml_engine.predictor.predict_risk(disease, values)` for a risk score, level and explanation
- `apps.ml_engine.predictor.what_if(...)` for "what if" simulations
- `apps.patients.models.Patient` / `Consultation` for stored history
- `templates/base.html` for the shared layout

## Rules
Only edit files inside this folder (plus a template folder named `templates/obj04_remote_monitoring/` if needed).
If you must change shared code (ml_engine, patients, core), open a pull request and tell the team.

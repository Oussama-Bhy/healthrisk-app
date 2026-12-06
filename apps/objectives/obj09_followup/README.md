# Objective 9: Suivi personnalisé du risque

Score de stacking à chaque consultation, explication SHAP, conseils ciblés et simulation « et si… ? ».

- **Users:** Patients chroniques et médecins
- **Datasets:** D9 (diabète, Pima) + D1 (cœur, comprehensive), voir `data/README.md`
- **Owner:** ChelbiSouha
- **Branch:** `feature/obj09-followup`
- **Additional work:** Website-wide chatbot (shared feature; coordinate with the team)

## What you can use
- `apps.ml_engine.predictor.predict_risk(disease, values)` for a risk score, level and explanation
- `apps.ml_engine.predictor.what_if(...)` for "what if" simulations
- `apps.patients.models.Patient` / `Consultation` for stored history
- `templates/base.html` for the shared layout

## Rules
Only edit files inside this folder (plus a template folder named `templates/obj09_followup/` if needed).
If you must change shared code (ml_engine, patients, core), open a pull request and tell the team.


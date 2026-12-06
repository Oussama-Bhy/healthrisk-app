# Objective 10: Prédiction des rendez-vous manqués (no-show)

Operations objective (not a disease objective). At booking time the model estimates the risk that a
patient will not show up, so reception can send a reminder first to the high-risk patients or offer to
reschedule. It is never used to refuse or overbook patients.

- **Users:** receptionists and clinic managers
- **Dataset (outside the article):** Kaggle "Medical Appointment No Shows", 110,527 appointments, 14 variables
  (https://www.kaggle.com/joniarroba/noshowappointments). Check the licence of the copy you use.
- **Owner:** rayen boughrara
- **Branch:** `feature/obj10-no-show`
- **URL:** `/objectives/no-show/`

## Business value
Fewer wasted appointment slots, shorter waiting lists, and reminders aimed at the patients who need them.

## Plan
1. Loader in `apps/ml_engine/datasets.py` (clean the data, add features such as days between booking and appointment, weekday). Do not commit the CSV.
2. Compare a few ensembles (Random Forest, one boosting model, stacking) with the team protocol: seed 42, same 6 metrics.
3. A screen: enter the appointment details, get a risk level and a suggested action.
4. Choose the threshold from a reminder budget (for example "we can call 20% of patients").

## Known limits (use them in the presentation)
- Strong class imbalance: report AUPRC and recall, not only accuracy.
- The same patient appears several times: split by patient, not by row, to avoid leakage.
- The `Handcap` column should be binary but goes up to 4: clean it and document the rule.
- Use only information known at prediction time (for example, exclude reminder messages sent later).
- One Brazilian city's data: a demonstration, not a tool ready for another hospital.
- Ethics: reminders and rescheduling help only; be careful with neighbourhood and social variables.

## Rules
Only edit files inside this folder (plus a template folder named `templates/obj10_no_show/` if needed).
If you must change shared code (ml_engine, patients, core), open a pull request and tell the team.

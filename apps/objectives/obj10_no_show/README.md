# Objective 10: Prédiction des rendez-vous manqués (no-show)

Operations objective (not a disease objective). At booking time the model estimates the risk that a
patient will not show up, so reception can call the high-risk patients first. It is a decision aid for
reminders. It is never used to refuse, overbook or move a patient.

- **Users:** receptionists and clinic managers
- **Dataset (outside the article):** Kaggle "Medical Appointment No Shows", 110,527 appointments, 14 variables
  (https://www.kaggle.com/joniarroba/noshowappointments). Check the licence of the copy you use.
- **Owner:** rayen boughrara
- **URL:** `/objectives/no-show/` (login required)

## How to run it

```
# 1. Put the Kaggle CSV here (git-ignored, never commit it):
#    data/NS_no_show_appointments.csv
# 2. Train and compare the models (about 2 minutes), writes results/comparison.csv
#    and apps/ml_engine/artifacts/no_show.joblib (not versioned)
python manage.py train_no_show
# 3. Run the site and open /objectives/no-show/
python manage.py runserver
# Tests
python manage.py test apps.objectives.obj10_no_show
```

Without a trained model the page still opens and tells you to run `train_no_show`.

## What is in this folder

| File | Role |
|---|---|
| `data.py` | Loader, cleaning rules, leakage-free history features, conversion of form inputs. No Django. |
| `modeling.py` | The 7 models, grouped cross-validation, the 6 metrics, artifact save/load, prediction, explanation. No Django. |
| `training.py`, `management/commands/train_no_show.py` | Training pipeline and its command. |
| `forms.py`, `views.py`, `advice.py`, `templates/`, `static/` | The screen: appointment details in, risk level and suggested action out. |
| `results/comparison.csv` | Mean and standard deviation of every metric for every model. |
| `tests.py`, `test_pipeline.py` | Screen tests (Django) and data/model tests (plain Python). |

## Cleaning rules (`data.clean`)
- 5 rows where the appointment date is before the booking date are dropped.
- 6 rows with an impossible age (negative or above 110) are dropped.
- `Handcap` goes from 0 to 4 although it looks yes/no: it becomes "any handicap" (0/1).
- Dates are compared by day (the file has no appointment time). `lead_days` = appointment day minus booking day.
- Result: 110,516 appointments, 62,296 patients, 20.2 % no-shows.

## Features (known when the appointment is booked)
`age`, `lead_days`, `appt_weekday`, `hypertension`, `diabetes`, `alcoholism`, `handicap`, `prev_appts`, `prev_noshows`,
`book_hour` (hour of the booking), `pending_other` (other appointments already booked and still to come).

- `prev_appts` / `prev_noshows` count only the patient's earlier appointments whose day had already passed
  when the new one was booked; `pending_other` counts only bookings made earlier. No future information leaks
  into the features (tested).
- **Left out on purpose:** `SMS_received` (sent after booking and driven by the lead time, so it would leak),
  `Neighbourhood`, `Scholarship` (social status) and `Gender`: the tool must not penalise patients for where they
  live or how much they earn.

## Protocol
Team protocol: seed 42, same 6 metrics (accuracy, precision, recall, F1, AUC, AUPRC). Two deliberate choices:
- **5-fold stratified CV split by patient** (`StratifiedGroupKFold`), because one patient has several appointments.
- **Reminder budget:** accuracy, precision, recall and F1 are computed by flagging the 20 % of appointments with
  the highest score (a clinic can only call so many people). AUC and AUPRC need no threshold. `lift` = precision
  divided by the 20.2 % base rate.

## Results (5-fold grouped CV, mean; AUC also ± std over folds)

| Model | Family | Accuracy | Precision | Recall | F1 | AUC | AUPRC | Lift |
|---|---|---|---|---|---|---|---|---|
| Stacking (RF + ET + HGB, méta-régression logistique) | stacking | 0.752 | 0.385 | 0.382 | 0.383 | 0.735 ± 0.004 | 0.366 | 1.91 |
| HistGradientBoosting | boosting | 0.751 | 0.383 | 0.379 | 0.381 | 0.735 ± 0.004 | 0.365 | 1.90 |
| Random Forest | bagging | 0.752 | 0.385 | 0.381 | 0.383 | 0.735 ± 0.004 | 0.365 | 1.90 |
| Gradient Boosting | boosting | 0.751 | 0.382 | 0.379 | 0.380 | 0.734 ± 0.004 | 0.362 | 1.89 |
| Extra Trees | bagging | 0.750 | 0.379 | 0.375 | 0.377 | 0.731 ± 0.004 | 0.360 | 1.88 |
| AdaBoost | boosting | 0.744 | 0.365 | 0.361 | 0.363 | 0.719 ± 0.003 | 0.334 | 1.81 |
| Régression logistique (référence) | référence | 0.737 | 0.348 | 0.344 | 0.346 | 0.671 ± 0.004 | 0.312 | 1.72 |

Reading:
- The three ensemble families all beat the logistic regression reference clearly (AUC 0.735 vs 0.671).
- Stacking, HistGradientBoosting and Random Forest are very close (AUC 0.735, 0.735, 0.735). Their gaps are far
  below the fold-to-fold standard deviation (0.004): **we cannot say one is better**. Stacking is deployed because
  it has the best mean AUPRC, but HistGradientBoosting gives the same quality in 9 s instead of 65 s.
- AdaBoost is slightly behind. Extra Trees is a bit below Random Forest.
- Calling the 20 % highest-risk patients catches about 38 % of all no-shows, 1.9 times better than calling at
  random. The model is useful for ordering reminders, not for predicting individual absences.
- Scores are reasonably calibrated (Brier 0.144, expected calibration error 0.025).
- Improvement history: with the first 9 features the best AUC was 0.731 and AUPRC 0.359. Adding `book_hour` and
  `pending_other` and tuning the boosting models gave +0.004 AUC and +0.007 AUPRC. We tried other features
  (booking weekday, month, days since the last visit, no-show rate); they added nothing worth keeping.
  The ceiling comes from the data: the file has few variables. Published studies on private hospital records
  with several years of history, distance and specialty reach higher, but those data are not public.

## Screen
The receptionist enters age, booking date and hour, appointment date, previous appointments and missed ones, other
appointments already booked, and four health flags. No name or identifier is asked or stored. The page shows the level (low / moderate / high), the estimated
probability, the inputs that move the score most (each input is replaced by the typical value and the score change is
measured; no SHAP needed) and a suggested action: call + alternative slot (high), SMS the day before (moderate),
standard reminder (low). "High" means the top 20 % of scores.

## Known limits
- Modest model: AUC 0.735. Many absences are not predictable from these variables.
- One Brazilian city, April to June 2016: a demonstration, to retrain on the clinic's own data before real use.
- History covers about six weeks only (the file's time span); a real clinic would have a longer history.
- Class imbalance (20 % no-shows): that is why AUPRC, recall and lift are reported, not only accuracy.
- Social and geographic variables are excluded for fairness; this also costs a little accuracy.
- Not validated in a real deployment: we do not know if the calls would actually reduce no-shows.

## Rules
Only edit files inside this folder. If you must change shared code (ml_engine, patients, core), open a pull
request and tell the team.

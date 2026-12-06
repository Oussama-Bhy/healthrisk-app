# Objective 3: Auto-évaluation du risque

Public questionnaire: the person answers about their symptoms and gets a risk level
(faible, modéré, élevé) with a plain-language recommendation. It never gives a diagnosis.

- **Users:** general public (no account needed)
- **Dataset:** D8 *Early stage diabetes risk prediction* (UCI, 520 rows, 251 distinct, 14 symptoms used), see `data/README.md`
- **Owner:** Oussama
- **Branch:** `feature/obj03-self-assessment`
- **URL:** `/objectives/self-assessment/`

## Files
- `views.py`: the questionnaire (validation, prediction, optional save to history)
- `advice.py`: ALL wording (levels, recommendations, disclaimer). A doctor can review this one file.
- `templates/obj03_self_assessment/assess.html`, `static/obj03/self_assessment.css`
- `tests.py`: 11 tests (public access, validation, levels, privacy, opt-in saving)

## Behaviour to keep
- Anonymous: nothing is stored. Logged-in patient: result saved only if they tick the box.
- Doctors are not offered the box (their saved screenings belong to objective 1).
- Without a trained model the page works on the demo heuristic and says so.

## Train the model
```bash
python manage.py download_data --disease diabetes_symptoms   # or put the CSV in data/D8_early_diabetes.csv
python manage.py train_baseline --disease diabetes_symptoms
```

## Why the form does not ask age or sex
The PDF suggests age in the questionnaire, but on D8 it made the model unusable: 88% of the unique
female rows are positive (58% for men), so a model trained with sex gave a woman with NO symptom an
82% risk, and age gave erratic scores (34% at 35 years, 11% at 50, 61% at 65, again with no symptom).
The model therefore uses the 14 symptoms only. A test (`test_symptoms_model_ignores_age_and_sex`) guards this.

## Known limits (use them in the presentation)
- D8 comes from patients of one hospital in Bangladesh, compared to non-diabetic people: selection
  bias, so scores near 97% will not hold in the general population.
- 269 of the 520 rows are exact duplicates; we keep 251. Keeping them gives 97.6% accuracy (the usual published figure), removing them about 90%.
- Only 251 distinct rows, so rare answer combinations are extrapolation. Example: "obesity as the only
  symptom" gives 62% (high), but it rests on ONE row of the dataset (one positive patient). The result is
  stable across random seeds, so it is what the data says, not training noise.
- Some associations are reversed by the sampling (alopecia: 29% of positives vs 50% of negatives; itching:
  50% vs 53%). The page only shows factors that RAISE the risk, so it never tells a user that a symptom protects.
- Self-reported symptoms are late signs of diabetes: this is awareness, not early detection.

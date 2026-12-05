# Objective 3: Auto-évaluation du risque

Public questionnaire: the person answers about their symptoms and gets a risk level
(faible, modéré, élevé) with a plain-language recommendation. It never gives a diagnosis.

- **Users:** general public (no account needed)
- **Dataset:** D8 *Early stage diabetes risk prediction* (UCI, 520 people, 16 answers), see `data/README.md`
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

## Known limits (use them in the presentation)
- D8 comes from patients of one hospital in Bangladesh, compared to non-diabetic people: selection
  bias, so scores near 97% will not hold in the general population.
- All answers are yes/no, so many rows can be identical; the loader drops exact duplicates and prints how many.
- Self-reported symptoms are late signs of diabetes: this is awareness, not early detection.

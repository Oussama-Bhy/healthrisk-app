# Objectif 9 — Suivi personnalisé du risque

Owner: ChelbiSouha. Branch: `souha`.

A doctor associated with a patient can record a diabetes or heart consultation, review and publish advice, and consult the patient's history. Patients can read their results and validated advice, compare an alternative input with the current model, and create or complete in-app reminders. Reminders are displayed in the app; they do not send notifications.

New consultations store whether a trained model or demonstration heuristic produced the score. The explanation computes exact single-reference Shapley values using the configured default profile. These explain the model relative to that profile; they are not causal effects. Earlier consultations may have different explanation methods. A simulation uses the currently installed model and is not a clinical outcome forecast. Stored scores are not necessarily comparable across models or diseases. This is a research prototype, not a validated medical device.

Doctor-patient associations are maintained in Django admin. A doctor can only access associated patients; patients can access their own follow-up. Health advice requires clinician review. D9 and D1 are diagnosis datasets, not longitudinal outcomes, so a trajectory of scores must not be presented as proven disease progression.

## Setup and training

Install the root requirements, run `python manage.py migrate`, and arrange doctor-patient associations in admin. Follow `data/README.md` to obtain the D9 and D1 CSVs, then:

```
python manage.py train_baseline --disease diabetes
python manage.py train_baseline --disease heart
python manage.py runserver
```

CSV files and trained `.joblib` artifacts are ignored by Git and need to be downloaded and trained on each deployment or shared separately in accordance with dataset terms. Without an artifact the shared engine falls back to a heuristic; the follow-up screen marks the source.

## Website assistant

The assistant appears on every page and answers from a limited, curated set of French navigation and health-information topics with links. It does not access patient data or use a generative language model; unsupported questions receive a fallback response. It is not a medical adviser. Expand and medically review the knowledge base before broader use. Shared files require team review. No automated notifications or integration with the unmerged objective 4 branch are included.

The chatbot searches a local index of MedlinePlus.gov English health-topic titles, synonyms and descriptions (downloaded 2026-12-05) and links to the original topic. It also retains the project navigation knowledge and curated links to WHO sources. Search is lexical, not a generative language model; language and coverage are limited. The MedlinePlus source archive and attribution appear in `apps/core/medlineplus_topics.json`. No clinical evaluation has been performed.

A separate research-only diabetes readmission evaluation is available to doctors from the follow-up index. Its held-out recall and precision are low; no patient prediction is exposed. Framingham is not included because the teaching data requires an authenticated BioLINCC request; see https://biolincc.nhlbi.nih.gov/teaching/.

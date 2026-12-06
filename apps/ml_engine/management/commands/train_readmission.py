"""Train a research-only 30-day diabetes readmission model with patient-disjoint splits."""
from pathlib import Path
import hashlib, json
import joblib
import numpy as np
import pandas as pd
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score, average_precision_score, confusion_matrix
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

NUMERIC = ['time_in_hospital', 'num_lab_procedures', 'num_procedures', 'num_medications', 'number_outpatient', 'number_emergency', 'number_inpatient', 'number_diagnoses']
CATEGORICAL = ['age', 'admission_type_id', 'A1Cresult', 'diabetesMed', 'change']
FEATURES = NUMERIC + CATEGORICAL

class Command(BaseCommand):
    help = 'Train a patient-disjoint research model for 30-day hospital readmission.'
    def add_arguments(self, parser):
        parser.add_argument('--csv', default='data/uci296/diabetic_data.csv')
        parser.add_argument('--seed', type=int, default=42)

    def handle(self, *args, **options):
        path = Path(options['csv'])
        if not path.exists():
            raise CommandError('Download UCI dataset 296 first; see data/README.md.')
        df = pd.read_csv(path, na_values='?')
        # Exclude death and hospice discharges: readmission is not comparable.
        df = df[~df['discharge_disposition_id'].isin([11, 13, 14, 19, 20, 21])].copy()
        y = (df['readmitted'] == '<30').astype(int).to_numpy()
        groups = df['patient_nbr'].to_numpy()
        x = df[FEATURES].copy()
        for col in CATEGORICAL:
            x[col] = x[col].fillna('missing').astype(str)
        outer = GroupShuffleSplit(n_splits=1, test_size=.2, random_state=options['seed'])
        dev, test = next(outer.split(x, y, groups))
        inner = GroupShuffleSplit(n_splits=1, test_size=.25, random_state=options['seed'] + 1)
        train_i, val_i = next(inner.split(x.iloc[dev], y[dev], groups[dev]))
        train, val = dev[train_i], dev[val_i]
        pre = ColumnTransformer([
            ('num', make_pipeline(SimpleImputer(strategy='median'), StandardScaler()), NUMERIC),
            ('cat', OneHotEncoder(handle_unknown='ignore'), CATEGORICAL),
        ])
        model = make_pipeline(pre, LogisticRegression(max_iter=1000))
        model.fit(x.iloc[train], y[train])
        val_p = model.predict_proba(x.iloc[val])[:, 1]
        # Select on validation only, prioritising recall subject to accuracy >= .72.
        candidates = []
        for threshold in np.arange(.05, .501, .005):
            pred = val_p >= threshold
            accuracy = accuracy_score(y[val], pred)
            if accuracy >= .72:
                candidates.append((recall_score(y[val], pred, zero_division=0), accuracy, float(threshold)))
        if not candidates:
            raise CommandError('No validation threshold satisfies the accuracy constraint.')
        threshold = max(candidates)[2]
        prob = model.predict_proba(x.iloc[test])[:, 1]
        pred = prob >= threshold
        metrics = {'accuracy': accuracy_score(y[test], pred), 'precision': precision_score(y[test], pred, zero_division=0), 'recall': recall_score(y[test], pred, zero_division=0), 'f1': f1_score(y[test], pred, zero_division=0), 'roc_auc': roc_auc_score(y[test], prob), 'auprc': average_precision_score(y[test], prob), 'prevalence': float(y[test].mean()), 'confusion_matrix': confusion_matrix(y[test], pred).tolist()}
        payload = {'model': model, 'features': FEATURES, 'threshold': threshold, 'metrics': metrics, 'split': 'patient-disjoint 60/20/20 train/validation/test', 'seed': options['seed'], 'dataset_sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'rows': len(df), 'source': 'UCI Diabetes 130-US Hospitals, DOI 10.24432/C5230J; CC BY 4.0'}
        settings.ML_ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
        output = settings.ML_ARTIFACTS_DIR / 'diabetes_readmission.joblib'
        joblib.dump(payload, output)
        self.stdout.write(json.dumps({k: v for k, v in payload.items() if k != 'model'}, indent=2))
        self.stdout.write(f'Saved {output}')
        if metrics['accuracy'] <= .70:
            self.stderr.write('Held-out accuracy did not exceed 70%; do not use this model.')

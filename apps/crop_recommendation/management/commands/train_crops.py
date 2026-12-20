import csv as csvlib
import os
from pathlib import Path

import joblib
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from ...ml.preprocessing import COLUMNS, SOIL_FIELDS, vector


class Command(BaseCommand):
    help = "Train a demonstration crop classifier. Pass --save to write the evaluated model."

    def add_arguments(self, parser):
        parser.add_argument('--csv', type=Path, default=settings.BASE_DIR / 'data/crop_remmendation_dataset.csv')
        parser.add_argument('--save', action='store_true')

    def handle(self, csv, save, **kwargs):
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.feature_extraction import DictVectorizer
        from sklearn.metrics import classification_report, balanced_accuracy_score
        from sklearn.model_selection import train_test_split
        from sklearn.pipeline import make_pipeline

        X, y = [], []
        with csv.open(encoding='utf-8-sig', newline='') as file:
            for line, row in enumerate(csvlib.DictReader(file), 2):
                try:
                    X.append(vector({key: row[col] for key, col in COLUMNS.items()}))
                    label = row['Recommended_Crop'].strip()
                    if not label:
                        raise ValueError('empty label')
                    y.append(label)
                except (KeyError, AttributeError, ValueError, TypeError) as exc:
                    raise CommandError(f'Invalid row {line}: {exc}') from exc
        train, test, labels, expected = train_test_split(X, y, test_size=.2, random_state=42, stratify=y)
        bundle = {'schema': 'field-v1'}
        for name, fields in [('model', COLUMNS), ('soil', SOIL_FIELDS)]:
            model = make_pipeline(DictVectorizer(sparse=False), RandomForestClassifier(
                n_estimators=80, min_samples_leaf=3, random_state=42, n_jobs=1))
            model.fit([{k: x[k] for k in fields} for x in train], labels)
            predicted = model.predict([{k: x[k] for k in fields} for x in test])
            self.stdout.write(name)
            self.stdout.write(classification_report(expected, predicted, zero_division=0, digits=3))
            self.stdout.write(f'Balanced accuracy: {balanced_accuracy_score(expected, predicted):.3f}')
            bundle[name] = model
        self.stdout.write('Random holdout only. Validate independently across farms and seasons.')
        if save:
            path = settings.BASE_DIR / os.getenv('ML_MODEL_PATH', 'ml_models/crop_recommendation/model.pkl')
            path.parent.mkdir(parents=True, exist_ok=True)
            temp = path.with_suffix('.tmp')
            joblib.dump(bundle, temp, compress=3)
            temp.replace(path)
            self.stdout.write(f'Saved {path}')

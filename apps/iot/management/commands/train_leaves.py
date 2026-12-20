from pathlib import Path

import joblib
from django.core.management.base import BaseCommand, CommandError
from PIL import Image

from ...vision import MODEL_PATH, describe


class Command(BaseCommand):
    help = 'Evaluate a leaf image baseline from one subfolder per class. Use --save to activate.'

    def add_arguments(self, parser):
        parser.add_argument('folder', type=Path)
        parser.add_argument('--save', action='store_true')

    def handle(self, folder, save, **kwargs):
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.metrics import classification_report
        from sklearn.model_selection import train_test_split

        x, y = [], []
        if not folder.is_dir():
            raise CommandError('Provide the parent folder of your class folders.')
        for label in sorted(folder.iterdir()):
            if not label.is_dir() or label.name.startswith('.'):
                continue
            paths = [p for p in sorted(label.rglob('*')) if p.suffix.lower() in ('.png', '.jpg', '.jpeg')]
            for path in paths:
                try:
                    x.append(describe(path))
                except (OSError, ValueError, Image.DecompressionBombError) as error:
                    raise CommandError(f'{path}: {error}') from error
                y.append(label.name)
        if len(set(y)) < 2 or any(y.count(c) < 10 for c in set(y)):
            raise CommandError('At least two classes and ten images per class required.')
        train, test, labels, expected = train_test_split(x, y, test_size=.2, random_state=42, stratify=y)
        model = RandomForestClassifier(n_estimators=100, random_state=42, class_weight='balanced')
        model.fit(train, labels)
        self.stdout.write(classification_report(expected, model.predict(test), zero_division=0))
        self.stdout.write('Experimental colour and edge baseline. Validate on independent fields and cameras.')
        if save:
            MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
            temp = MODEL_PATH.with_suffix('.tmp')
            joblib.dump(model, temp, compress=3)
            temp.replace(MODEL_PATH)
            self.stdout.write(f'Saved {MODEL_PATH}')

from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import os

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import SimpleTestCase
from PIL import Image

from apps.crop_recommendation.ml.predictor import predict_crop
from apps.crop_recommendation.ml.preprocessing import COLUMNS
from .vision import screen, classifier


class TrainingTests(SimpleTestCase):
    def test_image_pipeline_with_test_colours_only(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            for label, colour in [('a', 'green'), ('b', 'yellow')]:
                folder = path / label
                folder.mkdir()
                for i in range(10):
                    Image.new('RGB', (64 + i, 64), colour).save(folder / f'{i}.png')
            model = path / 'test.pkl'
            with patch('apps.iot.management.commands.train_leaves.MODEL_PATH', model), patch('apps.iot.vision.MODEL_PATH', model):
                call_command('train_leaves', str(path), save=True, stdout=StringIO())
                image = BytesIO()
                Image.new('RGB', (80, 90), 'yellow').save(image, 'PNG')
                self.assertEqual(screen(SimpleUploadedFile('leaf.png', image.getvalue()))['label'], 'b')
                classifier.cache_clear()

    def test_crop_train_and_predict(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            csv = path / 'sample.csv'
            csv.write_text(','.join(COLUMNS.values()) + ',Recommended_Crop\n' +
                           '30,15,26,7,30,25,45,300,Loamy,North,Rabi,Drip,Wheat\n' * 25 +
                           '70,35,50,6,55,26,80,1200,Clay,West,Kharif,Canal,Rice\n' * 25)
            features = dict(zip(COLUMNS, [30,15,26,7,30,25,45,300,'Loam','North','Rabi','Drip']))
            with patch.dict(os.environ, ML_MODEL_PATH=str(path / 'test.pkl')):
                call_command('train_crops', '--csv', str(csv), '--save', stdout=StringIO())
                result = predict_crop(features)
                self.assertEqual(result['source'], 'ml')
                self.assertEqual(result['crop'], 'Wheat')
                self.assertLessEqual(result['confidence'], 1)
                soil = predict_crop({k: features[k] for k in list(COLUMNS)[:5] + ['soil_type']})
                self.assertEqual(soil['source'], 'soil-ml')

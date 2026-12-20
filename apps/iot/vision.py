"""Optional experimental image screening. No uploaded images are persisted."""
from functools import lru_cache

import joblib
import numpy as np
from django.conf import settings
from PIL import Image, ImageFilter, ImageOps

MODEL_PATH = settings.BASE_DIR / 'ml_models' / 'sugarcane' / 'leaf.pkl'


def describe(source):
    with Image.open(source, formats=('JPEG', 'PNG')) as image:
        if image.width * image.height > 16000000 or min(image.size) < 48:
            raise ValueError('Use a 48px or larger image up to 16 MP.')
        image.thumbnail((256, 256))
        rgb = ImageOps.exif_transpose(image).convert('RGB').resize((128, 128))
        channels = (*rgb.convert('HSV').split(), rgb.convert('L').filter(ImageFilter.FIND_EDGES))
        features = []
        for channel in channels:
            array = np.asarray(channel)
            for block in (array, array[:64, :64], array[:64, 64:], array[64:, :64], array[64:, 64:]):
                counts, _ = np.histogram(block, bins=16, range=(0, 256))
                features.extend(counts / block.size)
        return features


@lru_cache(maxsize=1)
def classifier(version):
    return joblib.load(MODEL_PATH)


def screen(upload):
    if upload.size > 6 * 1024 * 1024:
        raise ValueError('Image exceeds 6 MB')
    features = describe(upload)
    model = classifier(MODEL_PATH.stat().st_mtime_ns)
    scores = model.predict_proba([features])[0]
    return {'label': str(model.classes_[scores.argmax()]), 'score': round(100 * float(max(scores)))}

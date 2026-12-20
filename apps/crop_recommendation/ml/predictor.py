import os
from functools import lru_cache
import joblib
from django.conf import settings
from .preprocessing import SOIL_FIELDS, numeric_vector, vector


@lru_cache(maxsize=1)
def load_model(path, modified):
    return joblib.load(path)


def predict_crop(features):
    soil = 'temperature' not in features
    path = settings.BASE_DIR / os.getenv('ML_MODEL_PATH', 'ml_models/crop_recommendation/model.pkl')
    if path.exists():
        try:
            model = load_model(path, path.stat().st_mtime_ns)
            if isinstance(model, dict) and model.get('schema') == 'field-v1':
                if soil:
                    model, inputs = model['soil'], [vector(features, SOIL_FIELDS)]
                else:
                    model, inputs = model['model'], [vector(features)]
            else:
                inputs = numeric_vector(features)
            if soil:
                scores = model.predict_proba(inputs)[0]
                order = scores.argsort()[::-1][:3]
                names = [str(model.classes_[i]) for i in order]
                return dict(crop=names[0], confidence=float(scores[order[0]]), source='soil-ml',
                            note='Exploratory ranking only. Compare ' + ', '.join(names) +
                                 '. Soil alone performed poorly on the sample data. Include weather and season before choosing a crop.')
            crop = str(model.predict(inputs)[0])
            score = float(max(model.predict_proba(inputs)[0])) if hasattr(model, 'predict_proba') else None
            return dict(crop=crop, confidence=score, source='ml',
                        note='Experimental model. Scores are not field success rates. Some crops are poorly represented.')
        except Exception:
            return fallback_prediction(features, 'Model unavailable. Showing a rule-based example.')
    return fallback_prediction(features)
def fallback_prediction(f, note=None):
    if 'temperature' not in f:
        return dict(crop='Unavailable', confidence=None, source='unavailable',
                    note='Train the soil-only model with manage.py train_crops --save.')
    # Transparent rule-based demonstration only; replace with a validated local model.
    if f['rainfall'] > 180 and f['moisture'] > 45: crop='Rice'
    elif f['ph'] < 6.2: crop='Potato'
    elif f['temperature'] > 28 and f['rainfall'] < 120: crop='Millet'
    elif f['nitrogen'] > 70: crop='Maize'
    else: crop='Pigeon pea'
    return {'crop':crop,'confidence':None,'source':'fallback','note':note or 'No trained model found; this is a rule-based demo, not an ML prediction.'}

import math
from apps.dashboard.language import canonical

FEATURE_ORDER = ('nitrogen','phosphorus','potassium','ph','moisture','temperature','humidity','rainfall')
COLUMNS = dict(zip(FEATURE_ORDER, ('N','P','K','Soil_pH','Soil_Moisture','Temperature','Humidity','Rainfall')))
COLUMNS.update(soil_type='Soil_Type', region='Region', season='Season', irrigation_type='Irrigation_Type')


def numeric_vector(features):
    return [[float(features[key]) for key in FEATURE_ORDER]]


SOIL_FIELDS = ('nitrogen', 'phosphorus', 'potassium', 'ph', 'moisture', 'soil_type')


def vector(features, columns=COLUMNS):
    result = {}
    for key in columns:
        if key in FEATURE_ORDER:
            value = float(features[key])
            if not math.isfinite(value):
                raise ValueError(key)
        else:
            value = canonical(features[key]).strip().lower()
            if not value:
                raise ValueError(key)
            if key == 'soil_type' and value == 'loam':
                value = 'loamy'
        result[key] = value
    return result

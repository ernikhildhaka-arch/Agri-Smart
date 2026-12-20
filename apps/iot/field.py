"""Measurements from a field station. Unknown channels stay empty."""
import math
from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from apps.crop_recommendation.services import fertility_plan, recommend
from apps.land.models import Farm
from apps.dashboard.language import canonical


INSECTS = {
    'bee': 'Bee activity', 'swarm': 'Possible swarm', 'wasp': 'Possible wasp',
    'hornet': 'Possible hornet', 'danger': 'Potentially hazardous insect',
    'unknown': 'Unidentified insect', 'none': 'No insects reported',
}
NUTRIENTS = ('nitrogen', 'phosphorus', 'potassium')
UNITS = ('mg/kg', 'kg/ha', 'ppm')


def texture_class(fractions):
    """USDA Soil Survey Manual, chapter 3, fine-earth texture classes."""
    if not isinstance(fractions, dict) or set(fractions) != {'sand', 'silt', 'clay'}:
        raise ValueError('Texture requires sand, silt and clay percentages')
    if any(type(v) not in (float, int) or not 0 <= v <= 100 for v in fractions.values()):
        raise ValueError('Invalid texture percentages')
    if not math.isclose(sum(fractions.values()), 100, abs_tol=1e-6):
        raise ValueError('Texture percentages must total 100')
    sand, silt, clay = (fractions[k] for k in ('sand', 'silt', 'clay'))
    if silt + 1.5 * clay < 15:
        return 'Sand'
    if silt + 2 * clay < 30:
        return 'Loamy sand'
    if clay >= 40:
        if sand > 45:
            return 'Sandy clay'
        return 'Silty clay' if silt >= 40 else 'Clay'
    if clay >= 35 and sand > 45:
        return 'Sandy clay'
    if clay >= 20 and silt < 28 and sand > 45:
        return 'Sandy clay loam'
    if clay >= 27:
        return 'Silty clay loam' if sand <= 20 else 'Clay loam'
    if silt >= 50:
        return 'Silt' if silt >= 80 and clay < 12 else 'Silt loam'
    if clay < 7 or sand > 52:
        return 'Sandy loam'
    return 'Loam'


def parse_soil(data):
    soil = {}
    for name, low, high in [('soil_temperature_c', -50, 100), ('ec_us_cm', 0, 1000000)]:
        if name in data:
            if type(data[name]) not in (float, int) or not low <= data[name] <= high:
                raise ValueError(f'Invalid {name}')
            soil[name] = data[name]
    if 'npk_source' in data:
        if data['npk_source'] != 'zts3002' or not all(k in data for k in NUTRIENTS):
            raise ValueError('Invalid NPK source')
        soil['npk_source'] = data['npk_source']
    for name in (*NUTRIENTS, 'ph'):
        if name in data:
            value = data[name]
            upper = 14 if name == 'ph' else 1000000
            if type(value) not in (float, int) or not 0 <= value <= upper:
                raise ValueError(f'Invalid {name}')
            soil[name] = value
    if 'npk_unit' in data:
        if data['npk_unit'] not in UNITS:
            raise ValueError('Use mg/kg, kg/ha or ppm for npk_unit')
        soil['npk_unit'] = data['npk_unit']
    if 'soil_type' in data:
        name = data['soil_type']
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 60:
            raise ValueError('Invalid soil type')
        soil['soil_type'] = name.strip()
    if 'texture' in data:
        if 'soil_type' in soil:
            raise ValueError('Send texture fractions or soil_type, not both')
        soil['soil_type'] = texture_class(data['texture'])
        soil['texture'] = data['texture']
    if 'ratings' in data:
        ratings = data['ratings']
        if not isinstance(ratings, dict) or any(
            k not in NUTRIENTS or v not in ('low', 'adequate', 'high') for k, v in ratings.items()
        ):
            raise ValueError('Invalid soil test ratings')
        soil['ratings'] = ratings
    return soil


def validate_insect(value):
    if not isinstance(value, str) or value not in INSECTS:
        raise ValueError('Invalid insect observation')
    return value


def match_field(device, data):
    """Only use coordinates when the owner explicitly enables portable GPS mode."""
    if not device.gps_mode:
        if 'latitude' in data or 'longitude' in data:
            raise ValueError('Enable GPS matching before sending coordinates')
        return device.farm
    lat, lon, accuracy = data.get('latitude'), data.get('longitude'), data.get('accuracy_m', 0)
    for value, low, high in ((lat, -90, 90), (lon, -180, 180), (accuracy, 0, 10000)):
        if type(value) not in (int, float) or not low <= value <= high:
            raise ValueError('GPS mode requires a valid position')
    candidates = Farm.objects.filter(owner_id=device.farm.owner_id, latitude__isnull=False,
                                     longitude__isnull=False, radius_m__isnull=False)
    matches = []
    for farm in candidates:
        a = (math.sin(math.radians(lat - farm.latitude) / 2) ** 2
             + math.cos(math.radians(lat)) * math.cos(math.radians(farm.latitude))
             * math.sin(math.radians(lon - farm.longitude) / 2) ** 2)
        distance = 12742000 * math.asin(min(1, math.sqrt(a)))
        if distance <= farm.radius_m + accuracy:
            matches.append((farm, distance))
    if len(matches) != 1 or matches[0][1] + accuracy > matches[0][0].radius_m:
        raise ValueError('GPS position must be inside one mapped field. Check the location and radius.')
    return matches[0][0]


def soil_inputs(reading, farm):
    if not reading:
        return {}
    initial = {name: reading.soil[name] for name in (*NUTRIENTS, 'ph') if name in reading.soil}
    initial.update(moisture=reading.soil_moisture,
                   soil_type=reading.soil.get('soil_type') or farm.soil_type)
    return initial


def last_soil_sample(readings):
    # A water-only update must not erase the most recent soil sample. Never
    # combine nutrients from one sample with moisture from a different sample.
    return readings.filter(Q(soil_moisture__isnull=False) | ~Q(soil={}) | Q(reason='fault')).first()


def expired(reading):
    return not reading or (not reading.simulated and timezone.now() - reading.timestamp > timedelta(seconds=45))


def soil_panel(reading, farm, stale):
    values = soil_inputs(reading, farm)
    soil = reading.soil if reading else {}
    ratings = soil.get('ratings', {})
    panel = {'sample': reading, 'stale': stale, 'texture': soil.get('soil_type') or farm.soil_type,
             'unit': soil.get('npk_unit', 'units missing'),
             'nutrients': [(key.title(), soil.get(key), ratings.get(key)) for key in NUTRIENTS],
             'current_plan': fertility_plan(farm.current_crop, ratings) if farm.current_crop else None}
    if (not stale and values and all(v is not None and v != '' for v in values.values())
            and 'npk_unit' in soil):
        result = recommend(values)
        if result['source'] == 'soil-ml':
            panel['suggestion'] = result
            panel['suggested_plan'] = fertility_plan(result['crop'], ratings)
            panel['unseen_texture'] = canonical(values['soil_type']).lower() not in ('clay', 'loam', 'loamy', 'sandy', 'silt')
        else:
            panel['model_missing'] = True
    return panel


def water_history(readings, farm, period):
    hours = {'1h': 1, '24h': 24, '7d': 168}.get(period, 24)
    start = timezone.now() - timedelta(hours=hours)
    series = readings.filter(water_level__isnull=False, timestamp__gte=start).order_by('timestamp', 'pk')
    rows = list(series.values_list('timestamp', 'water_level', 'water_depth_cm'))
    if not rows:
        return None
    # Keep the minimum and maximum in each time bucket so brief peaks remain visible.
    first, last = rows[0][0], rows[-1][0]
    span = (last - first).total_seconds()
    points = []
    if len(rows) > 240:
        buckets = {}
        for row in rows:
            bucket = int(120 * (row[0] - first).total_seconds() / (span or 1))
            buckets.setdefault(bucket, []).append(row)
        selected = {rows[0], rows[-1]}
        for group in buckets.values():
            selected.add(min(group, key=lambda row: row[1]))
            selected.add(max(group, key=lambda row: row[1]))
        plotted = sorted(selected, key=lambda row: row[0])
    else:
        plotted = rows
    for stamp, level, depth in plotted:
        x = 36 + 660 * (stamp - first).total_seconds() / span if span else 366
        points.append((round(x), round(172 - 1.5 * level), stamp, level, depth))
    return dict(points=points, start=first, end=last, count=len(rows),
                peak=max(row[1] for row in rows), latest=rows[-1][1], depth=rows[-1][2],
                delta=round(rows[-1][1] - rows[0][1], 2),
                threshold=round(172 - 1.5 * farm.water_limit), recent=rows[-8:][::-1])

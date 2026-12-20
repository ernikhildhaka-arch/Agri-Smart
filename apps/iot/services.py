from datetime import timedelta

from django.db import transaction
from django.db.models import Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from .models import IoTAlert, IoTReading
from apps.dashboard.language import canonical
from .field import INSECTS, expired, last_soil_sample, parse_soil, soil_panel, water_history

CROP_MOISTURE_RANGES = {
    'rice': (60, 85), 'paddy': (60, 85), 'wheat': (35, 55), 'maize': (40, 60),
    'corn': (40, 60), 'potato': (45, 65), 'sugarcane': (55, 75), 'cotton': (40, 60),
}
REASONS = {
    'dry': 'Dry soil', 'target': 'Moisture target reached',
    'water': 'Field water limit reached', 'timeout': 'Run limit reached — inspect and reset',
    'fault': 'Sensor fault — check probes', 'disabled': 'Monitoring only',
    'idle': 'Waiting for dry soil', 'offline': 'Connection lost',
    'interlock': 'Safety switch open', 'cooldown': 'Soak delay',
}


def moisture_range_for(farm):
    crop = canonical(farm.current_crop or '').lower().replace(' ', '')
    return next((limits for name, limits in CROP_MOISTURE_RANGES.items() if name in crop), (35, 60))


def set_alert(device, topic, severity=None, message=''):
    active = device.alerts.filter(field=device.farm, topic=topic, resolved=False)
    if not severity:
        active.update(resolved=True)
        return
    keep = active.filter(severity=severity).first()
    active.exclude(pk=keep.pk if keep else None).update(resolved=True)
    IoTAlert.objects.update_or_create(
        device=device, field=device.farm, topic=topic, severity=severity, resolved=False,
        defaults={'message': message},
    )


def evaluate_water_status(reading):
    device = reading.device
    field = device.farm
    low, high = moisture_range_for(device.farm)
    soil, water = reading.soil_moisture, reading.water_level
    if soil is not None:
        severity = 'low' if soil < low else 'high' if soil > high else None
        set_alert(device, 'soil', severity, f'Soil moisture {soil:g}% outside {low}–{high}% target.')
    if water is not None:
        high_water = water >= field.water_limit
        set_alert(device, 'field', 'high' if high_water else None,
                  f'High water at {water:g}% of probe range (limit {field.water_limit}%). Check the field and irrigation.')
        recent = device.readings.filter(
            field=field, simulated=reading.simulated, water_level__isnull=False,
            timestamp__gte=reading.timestamp - timedelta(minutes=5), timestamp__lt=reading.timestamp,
        )
        previous = recent.first()
        if high_water or not previous or water < previous.water_level:
            set_alert(device, 'rise')
        else:
            low_point = recent.order_by('water_level').first()
            change = water - low_point.water_level
            set_alert(device, 'rise', 'high' if change >= field.rise_limit else None,
                      f'Water rising quickly. Up {change:g} percentage points within 5 minutes to {water:g}%.')
    if reading.pump_on is not None:
        dangerous = reading.pump_on and (
            (water is not None and water >= field.water_limit) or (soil is not None and soil >= high)
        )
        issue = reading.reason in ('timeout', 'fault', 'interlock') or dangerous
        set_alert(device, 'pump', 'high' if issue else None,
                  'Pump still ON at cutoff. Check immediately.' if dangerous else REASONS.get(reading.reason, ''))


def insect_alert(reading):
    reports = []
    if reading.insect and reading.insect != 'none':
        reports.append(INSECTS[reading.insect])
    if reading.scan:
        scan = reading.scan
        for i, plant in enumerate(scan['plants'], 1):
            kind = plant.get('insect')
            if kind and kind != 'none':
                number = (scan['batch'] - 1) * 4 + i
                reports.append(f"{INSECTS[kind]} at row {scan['row']}, plant {number}")
    if reports:
        set_alert(reading.device, 'insect', 'high', ('. '.join(reports) + '. Keep your distance. Verify before entry.')[:255])
    elif reading.insect == 'none':
        set_alert(reading.device, 'insect')


@transaction.atomic
def ingest_reading(device, values, simulated=False, field=None):
    if field is not None:
        device.farm = field
    reading = IoTReading.objects.create(device=device, simulated=simulated, field=device.farm,
                                        crop=device.farm.current_crop, **values)
    device.last_seen = reading.timestamp
    device.status = 'demo' if simulated else 'online'
    device.save(update_fields=['farm', 'last_seen', 'status'])
    if not device.rover:
        evaluate_water_status(reading)
    insect_alert(reading)
    return reading


def simulated_values(device, mode='normal'):
    low, high = moisture_range_for(device.farm)
    # Each scenario represents a separate, compressed interval.
    samples = {
        'normal': ((low + high) / 2, 10, False, 0, 'idle'),
        'low': (low - 8, 5, True, 30000, 'dry'),
        'target': (high, 20, False, 120000, 'target'),
        'high': (high + 5, max(95, device.farm.water_limit), False, 15000, 'water'),
        'timeout': (low - 5, 10, False, 60000, 'timeout'),
    }
    if mode == 'rise':
        last = device.readings.filter(field=device.farm, simulated=True, water_level__isnull=False).first()
        level = min(100, (last.water_level if last else 10) + device.farm.rise_limit + 2)
        samples['rise'] = (low, level, False, 0, 'water' if level >= device.farm.water_limit else 'idle')
    soil, level, on, ms, reason = samples[mode]
    chemistry = parse_soil(dict(nitrogen=68, phosphorus=24, potassium=56, ph=6.4, npk_unit='mg/kg',
                                texture={'sand': 40, 'silt': 40, 'clay': 20},
                                ratings={'phosphorus': 'low', 'nitrogen': 'adequate'}))
    return dict(soil_moisture=soil, water_level=level, temperature=28, humidity=62,
                soil=chemistry,
                pump_on=on, runtime_ms=ms, reason=reason)


def duration(ms):
    seconds = ms // 1000
    return f'{seconds // 3600:02}:{seconds // 60 % 60:02}:{seconds % 60:02}'


def device_card(device, period='24h'):
    readings = device.readings.filter(simulated=device.demo, field=device.farm)
    latest = readings.first()
    today = timezone.localdate()
    start = today - timedelta(days=6)
    totals = {
        row['day']: row['ms'] for row in readings.filter(timestamp__date__gte=start)
        .annotate(day=TruncDate('timestamp')).values('day').annotate(ms=Sum('runtime_ms')).order_by()
    }
    scale = max([1, *totals.values()])
    bars = []
    for offset in range(7):
        day = start + timedelta(days=offset)
        ms = totals.get(day, 0)
        bars.append((day, duration(ms) if day in totals else '—', round(ms * 100 / scale)))
    soil = None
    if not device.rover:
        sample = last_soil_sample(readings)
        soil = soil_panel(sample, device.farm, expired(sample) or sample.reason == 'fault')
    return dict(device=device, latest=latest, stale=not device.demo and expired(latest), bars=bars,
                water=water_history(readings, device.farm, period) if not device.rover else None,
                soil=soil,
                today=duration(totals.get(today, 0)), week=duration(sum(totals.values())),
                reason=REASONS.get(latest.reason, '') if latest else '',
                alerts=device.alerts.filter(field=device.farm, resolved=False), range=moisture_range_for(device.farm))

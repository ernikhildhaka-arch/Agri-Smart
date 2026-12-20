import csv
import hashlib
import json
import re
import secrets

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from django.http import JsonResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_http_methods
from django.utils.translation import override
from apps.dashboard.language import display, hindi

from .models import Device, IoTReading, IoTAlert
from .field import INSECTS, match_field, parse_soil, validate_insect
from .vision import MODEL_PATH, screen
from PIL import Image
from .rover import demo_scan, scan_rows, validate_scan
from .services import REASONS, device_card, ingest_reading, simulated_values, moisture_range_for, insect_alert


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


class CSVBuffer:
    def write(self, row):
        return row


def export_rows(device, localized=False):
    writer = csv.writer(CSVBuffer())
    channels = [] if device.rover else ['water_depth_cm', 'soil_temperature_c', 'ec_us_cm', 'npk_source']
    headers = ['timestamp_utc', 'simulated', 'soil_pct', 'field_probe_pct', 'air_c', 'humidity_pct',
                           'relay_on', 'runtime_ms', 'reason', 'row', 'stop', 'plant', 'standing_water',
                           'movement', 'unexpected_flow', 'pest', 'disease', 'field_id', 'crop', 'nitrogen',
                           'phosphorus', 'potassium', 'npk_unit', 'ph', 'soil_type', 'insect'] + channels
    if localized:
        yield '\ufeff'
        yield writer.writerow([
            'समय (यूटीसी)', 'अभ्यास', 'मिट्टी की नमी (%)', 'जलस्तर (%)', 'हवा का तापमान (°से.)', 'आर्द्रता (%)',
            'रिले चालू', 'चलने का समय (मिलीसेकंड)', 'कारण', 'कतार', 'पड़ाव', 'पौधा', 'जमा पानी', 'हलचल',
            'असामान्य बहाव', 'हानिकारक कीट', 'रोग', 'खेत संख्या', 'फसल', 'नाइट्रोजन', 'फॉस्फोरस', 'पोटैशियम',
            'पोषक तत्वों की इकाई', 'पीएच', 'मिट्टी का प्रकार', 'कीट',
        ] + (['गहराई (सेमी)', 'मिट्टी का तापमान (°से.)', 'चालकता (माइक्रोसीमेंस/सेमी)', 'पोषक तत्वों का स्रोत'] if channels else []))
    else:
        yield writer.writerow(headers)

    def row(values):
        if localized:
            # Streaming responses are consumed after the request language context exits.
            with override('hi'):
                values[8] = REASONS.get(values[8], '')
                values[25] = INSECTS.get(values[25], '')
                values = [display('Yes' if v else 'No') if type(v) is bool else display(v) for v in values]
        return writer.writerow(values)

    def safe(value):
        return "'" + value if value.lstrip().startswith(('=', '+', '-', '@')) else value

    for reading in device.readings.filter(simulated=device.demo, field__owner=device.farm.owner).order_by('timestamp').iterator():
        stamp = [reading.timestamp.isoformat(), reading.simulated]
        extra = [reading.field_id, safe(reading.crop),
                 *(reading.soil.get(k) for k in ('nitrogen', 'phosphorus', 'potassium', 'npk_unit', 'ph')),
                 safe(reading.soil.get('soil_type', ''))]
        scan = reading.scan
        if scan:
            for i, plant in enumerate(scan['plants']):
                yield row(stamp + [plant.get('moisture')] + [None] * 6 + [
                    scan['row'], scan['batch'], 4 * (scan['batch'] - 1) + i + 1, plant.get('wet'),
                    scan['movement'], scan['flow'], plant.get('pest'), plant.get('disease')] +
                    extra + [plant.get('insect', reading.insect)])
        else:
            yield row(stamp + [reading.soil_moisture, reading.water_level, reading.temperature,
                                          reading.humidity, reading.pump_on, reading.runtime_ms,
                                          reading.reason if reading.reason in REASONS else ''] + [None] * 8 +
                                  extra + [reading.insect, reading.water_depth_cm,
                                           *(reading.soil.get(k) for k in channels[1:])])


@login_required
def history(request, pk):
    device = get_object_or_404(Device, pk=pk, farm__owner=request.user)
    return StreamingHttpResponse(export_rows(device, hindi() and request.GET.get('format') != 'raw'), content_type='text/csv',
                                 headers={'Content-Disposition': f'attachment; filename="zone-{pk}.csv"'})


@login_required
@require_POST
def leaf(request, pk):
    reading = get_object_or_404(IoTReading, pk=pk, device__farm__owner=request.user, field__owner=request.user,
                                scan__isnull=False)
    index = request.POST.get('index')
    if not MODEL_PATH.is_file():
        messages.warning(request, 'Train the leaf model first. No prediction made.')
    elif index not in ('0', '1', '2', '3') or 'photo' not in request.FILES:
        messages.error(request, 'Choose a plant and image.')
    else:
        try:
            result = screen(request.FILES['photo'])
        except (ValueError, OSError, Image.DecompressionBombError):
            messages.error(request, 'Check the leaf model and image. Use JPEG or PNG up to 6 MB and 16 MP.')
        else:
            reading.scan['plants'][int(index)]['screen'] = result
            reading.save(update_fields=['scan'])
    return redirect('iot:monitor')


@login_required
@require_POST
def review(request, pk):
    reading = get_object_or_404(IoTReading, pk=pk, device__farm__owner=request.user,
                                field__owner=request.user, device__demo=False, scan__isnull=False)
    index, flag, value = (request.POST.get(k) for k in ('index', 'flag', 'value'))
    if index not in ('0', '1', '2', '3') or flag not in ('pest', 'disease', *INSECTS) or value not in ('yes', 'no'):
        return JsonResponse({'error': 'Invalid observation'}, status=400)
    plant = reading.scan['plants'][int(index)]
    if flag in INSECTS:
        plant['insect'] = flag if value == 'yes' else 'none'
    else:
        plant[flag] = value == 'yes'
        plant[flag + '_manual'] = True
    reading.save(update_fields=['scan'])
    if flag in INSECTS and reading.field_id == reading.device.farm_id:
        insect_alert(reading)
    return redirect('iot:monitor')


@login_required
@never_cache
def monitor(request):
    devices = Device.objects.filter(farm__owner=request.user).select_related('farm')
    cards = []
    period = request.GET.get('period', '24h')
    if period not in ('1h', '24h', '7d'):
        period = '24h'
    for device in devices:
        card = device_card(device, period)
        if device.rover:
            card['scans'] = list(scan_rows(device))
        cards.append(card)
    return render(request, 'iot/monitor.html', {'device_cards': cards, 'farms': request.user.farms.all(),
                                                'leaf_ready': MODEL_PATH.is_file(), 'period': period})


@login_required
@require_http_methods(['GET', 'POST'])
@never_cache
def remove(request, pk):
    device = get_object_or_404(Device, pk=pk, farm__owner=request.user)
    if request.method == 'POST' and request.POST.get('confirm') == device.device_id:
        name = device.device_name
        device.delete()
        messages.success(request, f'Removed {name} and its monitoring history.')
        return redirect('iot:monitor')
    return render(request, 'iot/remove.html', {'device': device},
                  status=400 if request.method == 'POST' else 200)


@login_required
@require_POST
def placement(request, pk):
    device = get_object_or_404(Device, pk=pk, farm__owner=request.user)
    field = get_object_or_404(request.user.farms, pk=request.POST.get('farm'))
    gps = request.POST.get('gps') == 'on' and not device.demo
    if gps and not field.radius_m:
        messages.error(request, 'Set the field centre and GPS radius in My Farm before enabling GPS.')
    else:
        device.farm = field
        device.gps_mode = gps
        device.save(update_fields=['farm', 'gps_mode'])
        messages.success(request, 'Field assignment updated. Check probe calibration and controller limits before irrigation.')
    return redirect('iot:monitor')


@login_required
@require_POST
def acknowledge(request, pk):
    alert = get_object_or_404(IoTAlert,
                              pk=pk, field__owner=request.user, device__farm__owner=request.user, topic='insect')
    alert.resolved = True
    alert.save(update_fields=['resolved'])
    return redirect('iot:monitor')


@login_required
@require_POST
@never_cache
def register(request):
    farm = get_object_or_404(request.user.farms, pk=request.POST.get('farm'))
    name = request.POST.get('name', '').strip()
    mode = request.POST.get('mode')
    if not 1 <= len(name) <= 100 or mode not in ('demo', 'live', 'demo-rover', 'live-rover'):
        messages.error(request, 'Enter a zone name and device type.')
        return redirect('iot:monitor')
    demo = mode.startswith('demo')
    key = secrets.token_urlsafe(32)
    device = Device.objects.create(
        farm=farm, device_id=secrets.token_hex(10), device_name=name,
        device_type=mode, demo=demo, rover=mode.endswith('rover'),
        key_digest='' if demo else digest(key),
    )
    if demo:
        return redirect('iot:monitor')
    return render(request, 'iot/setup.html', {'device': device, 'key': key,
                                             'limits': moisture_range_for(farm)})


@login_required
@require_POST
@never_cache
def rotate(request, pk):
    device = get_object_or_404(Device, pk=pk, farm__owner=request.user, demo=False)
    key = secrets.token_urlsafe(32)
    device.key_digest = digest(key)
    device.save(update_fields=['key_digest'])
    return render(request, 'iot/setup.html', {'device': device, 'key': key,
                                             'limits': moisture_range_for(device.farm)})


@login_required
@require_POST
def simulate(request, pk):
    device = get_object_or_404(Device, pk=pk, farm__owner=request.user, demo=True)
    mode = request.POST.get('mode')
    if device.rover:
        values = {'scan': demo_scan(device)}
    elif mode in ('normal', 'low', 'target', 'high', 'timeout', 'rise'):
        values = simulated_values(device, mode)
    else:
        return JsonResponse({'error': 'Invalid mode'}, status=400)
    ingest_reading(device, values, simulated=True)
    response = redirect('iot:monitor')
    if request.GET.get('period') in ('1h', '24h', '7d'):
        response['Location'] += '?period=' + request.GET['period']
    response['Location'] += f'#zone-{device.pk}'
    return response


def parse_values(data, rover):
    if not isinstance(data, dict):
        raise ValueError('Expected a JSON object')
    values = {}
    if 'sample_id' in data:
        if not isinstance(data['sample_id'], str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,48}', data['sample_id']):
            raise ValueError('Invalid sample ID')
        values['sample_id'] = data['sample_id']
    if rover:
        values['scan'] = validate_scan(data.get('scan'))
        return values
    soil = parse_soil(data)
    if set(soil) - {'npk_unit', 'ratings'}:
        values['soil'] = soil
    if 'insect' in data:
        values['insect'] = validate_insect(data['insect'])
    if 'water_depth_cm' in data and 'water_level' not in data:
        raise ValueError('Include calibrated water_level with water_depth_cm')
    for field in ('soil_moisture', 'water_level', 'humidity', 'temperature', 'water_depth_cm'):
        if field in data:
            value = data[field]
            lower, upper = {'temperature': (-50, 70), 'water_depth_cm': (0, 450)}.get(field, (0, 100))
            if type(value) not in (int, float) or not lower <= value <= upper:
                raise ValueError(f'Invalid {field}')
            values[field] = value
    if any(k in data for k in ('pump_on', 'runtime_ms', 'reason')):
        ms = data.get('runtime_ms', 0)
        reason = data.get('reason', '')
        if type(data.get('pump_on')) is not bool or type(ms) is not int or not 0 <= ms <= 60000:
            raise ValueError('Invalid pump report')
        if ms and 'sample_id' not in values:
            raise ValueError('Runtime requires a unique sample ID')
        if not isinstance(reason, str) or (reason and reason not in REASONS):
            raise ValueError('Unknown pump state')
        values.update(pump_on=data['pump_on'], runtime_ms=ms, reason=reason)
    if not set(values) - {'sample_id'}:
        raise ValueError('At least one reading is required')
    return values


@csrf_exempt
@require_POST
def ingest(request, device_id):
    supplied = request.headers.get('X-IOT-API-KEY', '')
    device = Device.objects.select_related('farm').filter(device_id=device_id, demo=False).first()
    expected = device.key_digest if device else ''
    if device and not expected and settings.IOT_API_KEY:
        expected = digest(settings.IOT_API_KEY)
    if not expected or not secrets.compare_digest(digest(supplied), expected):
        return JsonResponse({'error': 'invalid device credentials'}, status=401)
    try:
        data = json.loads(request.body.decode('utf-8'))
        values = parse_values(data, device.rover)
        field = match_field(device, data)
        reading = ingest_reading(device, values, field=field)
    except (ValueError, RecursionError) as error:
        return JsonResponse({'error': str(error)}, status=400)
    except IntegrityError:
        if values.get('sample_id') and device.readings.filter(sample_id=values['sample_id']).exists():
            return JsonResponse({'duplicate': True})
        raise
    alerts = list(device.alerts.filter(field=field, resolved=False).values_list('message', flat=True))
    return JsonResponse({'id': reading.id, 'device_id': device_id,
                         'field': field.name, 'crop': field.current_crop,
                         'timestamp': reading.timestamp.isoformat(),
                         'alert': alerts[0] if alerts else None, 'alerts': alerts}, status=201)

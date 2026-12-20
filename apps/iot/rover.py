from .services import moisture_range_for
from .field import INSECTS, validate_insect


def validate_scan(scan):
    if not isinstance(scan, dict):
        raise ValueError('scan object required')
    for key in ('row', 'batch'):
        if type(scan.get(key)) is not int or not 1 <= scan[key] <= 10000:
            raise ValueError('Invalid row or batch')
    plants = scan.get('plants')
    if not isinstance(plants, list) or len(plants) != 4:
        raise ValueError('Exactly four plant observations required')
    for plant in plants:
        if not isinstance(plant, dict) or set(plant) - {'moisture', 'wet', 'pest', 'disease', 'insect'}:
            raise ValueError('Invalid plant fields')
        m = plant.get('moisture')
        if 'insect' in plant:
            validate_insect(plant['insect'])
        if m is None and not any(plant.get(key) is not None for key in ('wet', 'pest', 'disease', 'insect')):
            raise ValueError('Provide at least one observation for each plant')
        if m is not None and (type(m) not in (int, float) or not 0 <= m <= 100):
            raise ValueError('Invalid moisture')
        for key in ('wet', 'pest', 'disease'):
            if plant.get(key) is not None and type(plant[key]) is not bool:
                raise ValueError('Invalid observation')
    for key in ('movement', 'flow'):
        if scan.get(key) is not None and type(scan[key]) is not bool:
            raise ValueError('Invalid batch flag')
    return {key: scan.get(key) for key in ('row', 'batch', 'plants', 'movement', 'flow')}


def scan_rows(device):
    low, high = moisture_range_for(device.farm)
    history = device.readings.filter(field=device.farm, simulated=device.demo, scan__isnull=False)[:12]
    for reading in history:
        scan = reading.scan
        rows = []
        for index, plant in enumerate(scan['plants']):
            m = plant.get('moisture')
            status = 'Unmeasured' if m is None else 'Dry' if m < low else 'Wet' if m > high else 'In range'
            plant = dict(plant, insect_label=INSECTS.get(plant.get('insect')))
            if plant.get('disease') or plant.get('pest') or plant.get('wet') or status in ('Dry', 'Wet'):
                plant['health'] = 'Needs inspection'
            elif plant.get('pest') is False and plant.get('disease') is False:
                plant['health'] = 'No visual flags'
            else:
                plant['health'] = 'Visual check pending'
            rows.append((4 * (scan['batch'] - 1) + index + 1, m, status, plant))
        yield reading, rows


def demo_scan(device):
    last = device.readings.filter(field=device.farm, simulated=True, scan__isnull=False).first()
    batch = last.scan['batch'] + 1 if last else 1
    low, high = moisture_range_for(device.farm)
    levels = [low - 6, low + 2, high + 3, high - 2]
    return dict(row=1, batch=batch, movement=batch % 2 == 1, flow=batch % 3 == 0,
                plants=[dict(moisture=levels[(i + batch) % 4], wet=(i + batch) % 4 == 2,
                             insect=('bee' if batch % 2 else 'wasp') if i == 1 else 'none',
                             pest=i == 1 and batch % 2 == 0, disease=i == 3 and batch % 2 == 1)
                        for i in range(4)])

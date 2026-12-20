import json
from pathlib import Path

from .locations import REGIONS

PORTALS = json.loads(Path(__file__).with_name('portals.json').read_text('utf-8'))
NORTH_EAST = {'03', '17', '18', '20', '26', '29', '30', '31'}
STATE_NAMES = {en: hi for en, hi, _ in REGIONS.values()}
STATE_NAMES['North East'] = 'पूर्वोत्तर'
CATEGORIES = {
    'Income': 'आय और पेंशन', 'Insurance': 'बीमा और राहत',
    'Credit': 'ऋण और निवेश', 'Inputs': 'बीज और खेती की सामग्री',
    'Irrigation': 'सिंचाई', 'Equipment': 'कृषि यंत्र',
    'Marketing': 'बिक्री और खरीद', 'Services': 'किसान सेवाएँ',
    'Livestock': 'पशुपालन और मत्स्य पालन',
}
FIELDS = ('name', 'benefits', 'eligibility', 'documents', 'steps')

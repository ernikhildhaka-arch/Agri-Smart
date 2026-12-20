"""Display translations only. Database and device protocol values remain stable."""
import json
import re
from pathlib import Path

from django.utils import translation
from django.utils.cache import patch_vary_headers


HI = json.loads(Path(__file__).with_name('hi.json').read_text(encoding='utf-8'))
WORDS = {key.casefold(): value for key, value in HI.items()}
# Free-text farm inputs can also be supplied in Hindi.
TERMS = ('Rice Wheat Sugarcane Millet Maize Pulses Vegetables Potato Cotton Tomato Barley '
         'Loam Clay Silt Sandy Sand Black Alluvial Red North South East West Central '
         'Kharif Rabi Zaid Canal Drip Rainfed Sprinkler Flood').split()
ENGLISH = {HI[key]: key for key in TERMS}
ENGLISH.update({'बाजरा': 'Pearl millet', 'ख़रीफ़': 'Kharif', 'जायद': 'Zaid',
                'मकई': 'Maize', 'चावल': 'Rice', 'ड्रिप': 'Drip', 'स्प्रिंकलर': 'Sprinkler'})


def canonical(value):
    return ENGLISH.get(value.strip(), value)


def language_middleware(get_response):
    def middleware(request):
        lang = request.session.get('site_language', request.COOKIES.get('agri_language'))
        request.LANGUAGE_CODE = 'hi' if lang == 'hi' else 'en'
        with translation.override(request.LANGUAGE_CODE):
            response = get_response(request)
            if response.get('Content-Type', '').startswith('text/html'):
                response.setdefault('Content-Language', request.LANGUAGE_CODE)
                patch_vary_headers(response, ['Cookie'])
            return response
    return middleware


def hindi():
    return translation.get_language() == 'hi'


def display(value):
    if not hindi() or value is None:
        return value
    text = str(value)
    return WORDS.get(text.casefold(), value)


def sentence(value):
    """Translate generated messages, including stored English alerts."""
    if not hindi() or not value:
        return value
    text = str(value)
    if text in HI:
        return HI[text]
    match = re.fullmatch(r'Removed (.+) and its monitoring history\.', text)
    if match:
        return f'{match[1]} और उसकी निगरानी का इतिहास हटा दिया गया है।'
    match = re.fullmatch(r'Soil moisture ([\d.]+)% outside (.+)% target\.', text)
    if match:
        return f'मिट्टी की नमी {match[1]}% है। यह {match[2]}% की तय सीमा से बाहर है।'
    match = re.match(r'High water at ([\d.]+)% of probe range \(limit ([\d.]+)%\)', text)
    if match:
        return f'जलस्तर अधिक है। माप {match[1]}% है और सीमा {match[2]}% है। खेत और सिंचाई जाँचें।'
    match = re.match(r'Water rising quickly\. Up ([\d.]+) percentage points within 5 minutes to ([\d.]+)%', text)
    if match:
        return f'जलस्तर तेज़ी से बढ़ रहा है। 5 मिनट में {match[1]} प्रतिशत अंक बढ़कर {match[2]}% हो गया है।'
    if 'Keep your distance' in text or re.search(r' at row \d+, plant ', text):
        from apps.iot.field import INSECTS
        for label in INSECTS.values():
            text = text.replace(label, display(label))
        text = re.sub(r' at row (\d+), plant (\d+)', r' · कतार \1, पौधा \2', text)
        return text.split('. Keep')[0].replace('. ', '। ') + '। दूरी बनाए रखें। प्रवेश से पहले पुष्टि करें।'
    if text.startswith('Exploratory ranking only. Compare '):
        crops = text.split('Compare ', 1)[1].split('. Soil')[0].split(', ')
        return ('यह प्रयोगात्मक सुझाव है। इन फसलों की तुलना करें — ' + ', '.join(map(display, crops)) +
                '। उदाहरण के आँकड़ों में केवल मिट्टी से मिले अनुमान कम सटीक थे। फसल चुनने से पहले मौसम और ऋतु भी देखें।')
    if text.startswith('Consider a soil-test-guided plan. Attention: '):
        items = text.split('Attention: ')[1].rstrip('.').split(', ')
        return 'मिट्टी की जाँच के आधार पर योजना बनाएँ। इन पर ध्यान दें — ' + ', '.join(map(display, items)) + '।'
    match = re.match(r'(\w+) rated (low|high)\.', text)
    if match:
        nutrient = display(match[1])
        if match[2] == 'low':
            return f'{nutrient} की मात्रा कम है। उचित स्रोत और समय के बारे में सलाह लें।'
        return f'{nutrient} की मात्रा अधिक है। और डालने से पहले पिछली मात्रा की समीक्षा करें।'
    if text.startswith('Please enter a correct '):
        return 'उपयोगकर्ता नाम या पासवर्ड गलत है। बड़े और छोटे अक्षर जाँचें।'
    if text.startswith('The password is too similar'):
        return 'पासवर्ड आपकी व्यक्तिगत जानकारी से बहुत मिलता है।'
    for rule, message in [
        (r'Ensure this value is greater than or equal to ([\d.-]+)\.', 'मान कम से कम {} होना चाहिए।'),
        (r'Ensure this value is less than or equal to ([\d.-]+)\.', 'मान अधिकतम {} होना चाहिए।'),
        (r'Ensure this value has at most (\d+) characters.*', 'अधिकतम {} अक्षर लिखें।'),
    ]:
        match = re.fullmatch(rule, text)
        if match:
            return message.format(match[1])
    return display(value)

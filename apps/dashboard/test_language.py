import csv
from pathlib import Path
import re
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.crop_recommendation.ml.preprocessing import vector, SOIL_FIELDS
from apps.crop_recommendation.services import fertility_plan
from apps.iot.models import Device
from apps.iot.services import moisture_range_for
from .language import HI


class LanguageTests(TestCase):
    def toggle(self, target='/'):
        return self.client.post('/language/toggle/', {'next': target}, follow=True)

    def login(self):
        user = get_user_model().objects.create_user('tester')
        self.client.force_login(user)
        return user.farms.create(name='My Farm One', location='दिल्ली', current_crop='धान',
                                 soil_type='दोमट', irrigation_type='नहर', area_acres=2)

    def test_public_pages_and_switch_back(self):
        page = self.toggle('/accounts/login/?next=/iot/')
        self.assertContains(page, '<html lang="hi">')
        self.assertContains(page, 'डैशबोर्ड में लॉग इन करें')
        self.assertEqual(page.wsgi_request.GET['next'], '/iot/')
        self.assertContains(page, f'value="{page.wsgi_request.get_full_path()}"')
        self.assertContains(self.client.get('/accounts/register/'), 'पासवर्ड में कम से कम 8 अक्षर')
        self.assertContains(self.client.get('/guide/'), 'हर खेत की जानकारी सहेजें')
        self.assertContains(self.toggle('/guide/'), 'Save each field')
        self.assertEqual(self.client.post('/language/toggle/', {'next': '//example.com/'}).url, '/')

    def test_hindi_fields_charts_and_forms(self):
        self.login()
        self.assertContains(self.toggle('/dashboard/'), 'श्रेणी के अनुसार खर्च')
        self.assertContains(self.client.get('/farm/'), 'My Farm One')
        self.assertContains(self.client.get('/farm/add/'), 'क्षेत्रफल (एकड़)')
        self.assertContains(self.client.get('/expenses/add/'), 'value="seeds">बीज')
        self.assertContains(self.client.get('/crops/?mode=soil'), 'केवल मिट्टी')
        self.assertContains(self.client.get('/profit/'), 'बीज की लागत')
        self.assertContains(self.client.get('/schemes/'), 'सरकारी योजनाओं की सूची')
        self.assertContains(self.client.post('/soil/', {'ph': 15}), '14')
        with patch('apps.chatbot.services._gemini_reply', return_value=(None, 'test')):
            self.assertContains(self.client.post('/assistant/', {'message': 'सिंचाई'}), 'नमी देखकर')

    def test_iot_history_and_alerts(self):
        farm = self.login()
        device = Device.objects.create(device_name='North Row', farm=farm, device_id='field', demo=True)
        self.toggle('/iot/?period=7d')
        self.client.post(f'/iot/{device.pk}/simulate/', {'mode': 'high'})
        page = self.client.get('/iot/')
        for label in ['क्षेत्र हटाएँ', 'जलस्तर अधिक है', 'पंप का रिले', 'धान', 'उर्वरक योजना', 'North Row']:
            self.assertContains(page, label)
        self.assertNotContains(page, 'Monitoring only')
        url = f'/iot/{device.pk}/history.csv'
        rows = list(csv.reader(b''.join(self.client.get(url).streaming_content).decode('utf-8-sig').splitlines()))
        self.assertEqual(rows[0][3], 'जलस्तर (%)')
        self.assertEqual(rows[1][8], 'खेत में जलस्तर की सीमा पूरी हुई')
        self.assertEqual(len(rows[1]), len(rows[0]))
        raw = self.client.get(url + '?format=raw')
        self.assertIn(b'field_probe_pct', b''.join(raw.streaming_content))
        self.assertContains(self.toggle('/iot/'), 'High water at')

    def test_hindi_inputs_keep_agronomy_and_model_categories(self):
        farm = self.login()
        self.assertEqual(moisture_range_for(farm), (60, 85))
        self.assertEqual(fertility_plan('धान')['url'], fertility_plan('Rice')['url'])
        inputs = dict(moisture=60, nitrogen=20, phosphorus=40, potassium=50, ph=7, soil_type='दोमट')
        self.assertEqual(vector(inputs, SOIL_FIELDS)['soil_type'], 'loamy')

    def test_template_dictionary_is_complete(self):
        for template in Path(settings.BASE_DIR, 'templates').rglob('*.html'):
            for _, text in re.findall(r"""{% tr (['"])(.*?)\1 %}""", template.read_text(encoding='utf-8')):
                self.assertIn(text, HI, template.name)

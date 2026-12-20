from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone

from .models import Device
from .services import device_card
from .views import digest


@override_settings(IOT_API_KEY='legacy')
class FieldTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('owner')
        self.client.force_login(self.user)
        self.farm = self.user.farms.create(name='North', current_crop='Sugar cane', area_acres=3,
                                           location='Pune', soil_type='Loam', irrigation_type='Drip')
        self.d = Device.objects.create(farm=self.farm, device_id='one', device_name='Row one',
                                       key_digest=digest('secret'))

    def send(self, body, key='secret'):
        return self.client.post('/iot/api/one/readings/', body, content_type='application/json',
                                HTTP_X_IOT_API_KEY=key)

    def simulate(self, mode):
        return self.client.post(f'/iot/{self.d.pk}/simulate/', {'mode': mode})

    def test_field_cutoff_and_runtime(self):
        body = dict(sample_id='boot-1', soil_moisture=0, water_level=0, runtime_ms=10000,
                    pump_on=True, reason='dry')
        self.assertEqual(self.send(body, 'legacy').status_code, 401)
        self.assertEqual(self.send(body).status_code, 201)
        self.assertEqual(self.send(body).status_code, 200)
        page = self.client.get('/iot/')
        self.assertContains(page, '<b>0%</b>Soil moisture')
        self.assertContains(page, '<b>0%</b>Field probe level')
        self.assertEqual(device_card(self.d)['week'], '00:00:10')
        self.send(dict(soil_moisture=76, water_level=80, pump_on=True))
        self.assertEqual(self.d.alerts.filter(resolved=False).count(), 3)
        self.send(dict(soil_moisture=75, water_level=10, pump_on=False, reason='target'))
        self.assertFalse(self.d.alerts.filter(resolved=False).exists())
        self.assertContains(self.client.get('/iot/'), 'Moisture target reached')

    def test_missing_and_stale(self):
        self.assertContains(self.client.get('/iot/'), 'Waiting for ESP')
        self.send({'soil_moisture': 20, 'pump_on': True})
        self.d.readings.update(timestamp=timezone.now() - timedelta(minutes=3))
        self.assertContains(self.client.get('/iot/'), 'Unknown')
        self.assertFalse(self.client.get(f'/crops/?device={self.d.pk}').context['prefilled'])

    def test_device_creation(self):
        response = self.client.post('/iot/register/', dict(farm=self.farm.pk, name='East', mode='live'))
        self.assertContains(response, 'Download secrets.h')
        self.assertContains(response, 'field-config.js')
        key = response.context['key']
        self.assertEqual(Device.objects.get(device_name='East').key_digest, digest(key))
        self.assertNotContains(self.client.get('/iot/'), key)
        replacement = self.client.post(f'/iot/{self.d.pk}/rotate/').context['key']
        self.assertEqual(self.send({'humidity': 55}).status_code, 401)
        self.assertEqual(self.send({'humidity': 55}, replacement).status_code, 201)

    def test_separation(self):
        self.assertEqual(self.simulate('low').status_code, 404)
        self.d.demo = True
        self.d.save()
        self.assertEqual(self.send({'soil_moisture': 40}).status_code, 401)
        for mode in ('low', 'target', 'high', 'timeout', 'normal'):
            self.assertEqual(self.simulate(mode).status_code, 302)
        self.assertEqual(device_card(self.d)['week'], '00:03:45')
        self.client.force_login(get_user_model().objects.create_user('other'))
        self.assertEqual(self.simulate('target').status_code, 404)
        self.assertEqual(self.client.get(f'/crops/?device={self.d.pk}').status_code, 404)
        self.assertNotContains(self.client.get('/iot/'), 'Row one')

    def test_live_rover(self):
        self.d.rover = True
        self.d.save()
        scan = dict(row=3, batch=2, plants=[dict(moisture=45)] * 4, movement=True, flow=True)
        self.assertEqual(self.send({'scan': scan}).status_code, 201)
        self.assertContains(self.client.get('/iot/'), 'Possible leak')
        reading = self.d.readings.get()
        response = self.client.post(f'/iot/review/{reading.pk}/', dict(index=2, flag='pest', value='yes'))
        self.assertEqual(response.status_code, 302)
        self.assertContains(self.client.get('/iot/'), 'Check (manual)')
        scan['plants'].pop()
        self.assertEqual(self.send({'scan': scan}).status_code, 400)

    def test_demo_rover(self):
        self.d.rover = self.d.demo = True
        self.d.save()
        self.simulate('scan')
        self.simulate('scan')
        response = self.client.get('/iot/')
        for i in range(1, 9):
            self.assertContains(response, f'Plant {i}</strong>')
        reading = self.d.readings.first()
        advice = self.client.get(f'/crops/?device={self.d.pk}&scan={reading.pk}&plant=2')
        self.assertEqual(advice.context['form'].initial['moisture'], reading.scan['plants'][2]['moisture'])
        csv = self.client.get(f'/iot/{self.d.pk}/history.csv')
        lines = b''.join(csv.streaming_content).splitlines()
        self.assertEqual(len(lines), 9)
        self.assertTrue(all(len(line.split(b',')) == 26 for line in lines))
        self.client.force_login(get_user_model().objects.create_user('other'))
        self.assertEqual(self.client.get(f'/iot/{self.d.pk}/history.csv').status_code, 404)

    def test_invalid(self):
        for data in ([], {'runtime_ms': 60001, 'pump_on': False}, {'pump_on': 'false'},
                     {'pump_on': True, 'runtime_ms': 5}, {'humidity': True}, {'water_level': 101}):
            self.assertEqual(self.send(data).status_code, 400)

    def test_crop_flow(self):
        self.send({'soil_moisture': 41.25})
        url = f'/crops/?device={self.d.pk}'
        form = self.client.get(url).context['form']
        self.assertEqual(form.initial['moisture'], 41.25)
        data = dict(form.initial, nitrogen=70, phosphorus=30, potassium=45, ph=6.5,
                    season='Kharif', temperature=25, humidity=58, rainfall=900, region='West')
        response = self.client.post(url, data)
        self.assertContains(response, 'Experimental crop suggestion')
        self.assertEqual(self.user.recommendations.get().moisture, 41.25)
        self.assertContains(self.client.post(url, dict(data, ph=20)), 'less than or equal to 14')

    def test_soil_only(self):
        self.send({'soil_moisture': 52})
        url = f'/crops/?device={self.d.pk}&mode=soil'
        form = self.client.get(url).context['form']
        self.assertEqual(len(form.fields), 6)
        self.assertEqual(form.initial['moisture'], 52)
        self.assertContains(self.client.post(url, dict(soil_type='Loam', nitrogen=60, phosphorus=30,
                                                       potassium=50, ph=7, moisture=52)), 'Experimental crop')

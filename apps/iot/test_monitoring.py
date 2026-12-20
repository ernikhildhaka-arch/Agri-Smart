import csv
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from apps.land.forms import FarmForm
from .models import Device
from .services import device_card
from .views import digest


class MonitoringTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('grower')
        self.client.force_login(self.user)
        self.attributes = dict(area_acres=2, location='Pune', soil_type='Clay', irrigation_type='Canal')
        self.rice = self.user.farms.create(name='East', current_crop='Rice', **self.attributes,
                                          latitude=18.5, longitude=73.8, radius_m=100)
        self.wheat = self.user.farms.create(name='West', current_crop='Wheat', **self.attributes,
                                           latitude=18.5, longitude=73.7, radius_m=100)
        self.d = Device.objects.create(farm=self.rice, device_id='portable', device_name='Unit A',
                                       key_digest=digest('key'))
        self.soil = dict(soil_moisture=64, nitrogen=74, phosphorus=25, potassium=53, npk_unit='mg/kg',
                         ph=6.3, soil_type='Loamy', ratings={'phosphorus': 'low'})

    def send(self, **body):
        return self.client.post('/iot/api/portable/readings/', body, content_type='application/json',
                                HTTP_X_IOT_API_KEY='key')

    def test_fieldnode_full_report(self):
        self.d.gps_mode = True
        self.d.save()
        payload = dict(sample_id='node-1', soil_moisture=65.8, water_level=60, water_depth_cm=6,
                       soil_temperature_c=-10.1, ec_us_cm=1000, ph=5.6, nitrogen=75,
                       phosphorus=28, potassium=90, npk_unit='mg/kg', npk_source='zts3002',
                       latitude=18.5, longitude=73.7, accuracy_m=10,
                       pump_on=False, runtime_ms=0, reason='disabled')
        self.assertEqual(self.send(**payload).status_code, 201)
        reading = self.d.readings.get()
        self.assertEqual(reading.field, self.wheat)
        self.assertIsNone(reading.temperature)
        self.assertEqual(reading.soil['ec_us_cm'], 1000)
        self.assertEqual(reading.water_depth_cm, 6)
        page = self.client.get('/iot/')
        for text in ('-10.1 °C', 'µS/cm', '6 cm', 'ZTS-3002 nutrient estimates'):
            self.assertContains(page, text)
        result = self.client.get(f'/iot/{self.d.pk}/history.csv')
        row = next(csv.DictReader(b''.join(result.streaming_content).decode().splitlines()))
        self.assertEqual(row['soil_temperature_c'], '-10.1')
        self.assertEqual(float(row['water_depth_cm']), 6)
        self.assertNotIn('latitude', row)

    def test_invalid_expansion_channels(self):
        for body in (dict(water_depth_cm=1), dict(water_level=90, water_depth_cm=-1),
                     dict(ec_us_cm=True), dict(soil_temperature_c=101), dict(npk_source='other')):
            self.assertEqual(self.send(**body).status_code, 400)
        self.assertFalse(self.d.readings.exists())

    def test_remove_requires_owner_and_explicit_confirmation(self):
        url = f'/iot/{self.d.pk}/remove/'
        other = Device.objects.create(farm=self.rice, device_id='other', device_name='Other zone')
        self.send(water_level=100)
        self.assertTrue(self.d.alerts.exists())
        self.assertContains(self.client.get('/iot/'), url)
        self.assertContains(self.client.get(url), 'Remove Unit A?')
        self.assertEqual(self.client.post(url, {}).status_code, 400)
        self.client.force_login(get_user_model().objects.create_user('visitor'))
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url, {'confirm': 'portable'}).status_code, 404)
        self.client.force_login(self.user)
        self.assertEqual(self.d.readings.count(), 1)
        self.assertRedirects(self.client.post(url, {'confirm': 'portable'}), '/iot/')
        self.assertFalse(self.d.readings.exists())
        self.assertFalse(self.d.alerts.exists())
        self.assertEqual(self.send(water_level=20).status_code, 401)
        self.assertEqual(self.rice.devices.get(), other)

    def test_remove_demo_rover(self):
        self.d.demo = self.d.rover = True
        self.d.save()
        self.client.post(f'/iot/{self.d.pk}/simulate/')
        self.assertEqual(self.d.readings.count(), 1)
        self.assertRedirects(self.client.post(f'/iot/{self.d.pk}/remove/', {'confirm': 'portable'}), '/iot/')
        self.assertFalse(self.d.readings.exists())

    def test_rise_high_and_recovery(self):
        self.rice.water_limit = 52
        self.rice.rise_limit = 8
        self.rice.save()
        for value in (30, 33, 38):
            self.assertEqual(self.send(water_level=value).status_code, 201)
        self.assertContains(self.client.get('/iot/'), 'Water rising quickly')
        self.assertEqual(self.send(water_level=52).json()['crop'], 'Rice')
        self.assertEqual(self.d.alerts.get(resolved=False).topic, 'field')
        card = device_card(self.d)
        self.assertEqual(card['water']['delta'], 22)
        self.assertEqual(card['water']['peak'], 52)
        self.send(water_level=4)
        self.assertFalse(self.d.alerts.filter(resolved=False).exists())
        self.assertContains(self.client.get('/iot/?period=1h'), 'Field water levels as a percentage')

    def test_old_and_missing_reports(self):
        self.send(water_level=0)
        self.d.readings.update(timestamp=timezone.now()-timedelta(hours=2))
        self.send(water_level=43)
        self.send(humidity=80)
        self.assertFalse(self.d.alerts.exists())
        self.assertEqual(device_card(self.d, '1h')['water']['count'], 1)
        self.assertEqual(device_card(self.d, '24h')['water']['count'], 2)

    def test_gps_is_opt_in_and_scoped(self):
        fix = dict(latitude=18.5, longitude=73.7, accuracy_m=3, water_level=35)
        self.assertEqual(self.send(**fix).status_code, 400)
        self.client.post(f'/iot/{self.d.pk}/placement/', dict(farm=self.rice.pk, gps='on'))
        self.assertEqual(self.send(water_level=32).status_code, 400)
        self.assertEqual(self.send(**dict(fix, longitude=73.8, water_level=90)).status_code, 201)
        response = self.send(**fix, sample_id='move')
        self.assertEqual(response.json()['crop'], 'Wheat')
        self.d.refresh_from_db()
        self.assertEqual(self.d.farm, self.wheat)
        self.assertEqual(device_card(self.d)['water']['peak'], 35)
        self.assertFalse(device_card(self.d)['alerts'].exists())
        self.assertEqual(self.send(**dict(fix, longitude=73.8), sample_id='move').status_code, 200)
        self.d.refresh_from_db()
        self.assertEqual(self.d.farm, self.wheat)
        other = get_user_model().objects.create_user('neighbour')
        foreign = other.farms.create(name='Other', latitude=18, longitude=74, radius_m=20, **self.attributes)
        self.assertEqual(self.send(latitude=18, longitude=74, water_level=25).status_code, 400)
        self.assertEqual(self.client.post(f'/iot/{self.d.pk}/placement/', {'farm': foreign.pk}).status_code, 404)
        self.user.farms.create(name='Overlap', latitude=18.5, longitude=73.7, radius_m=15, **self.attributes)
        self.assertEqual(self.send(**fix).status_code, 400)
        self.assertEqual(self.d.readings.count(), 2)

    def test_placement_and_csv_history(self):
        self.send(**self.soil)
        self.client.post(f'/iot/{self.d.pk}/placement/', {'farm': self.wheat.pk})
        self.assertFalse(self.client.get(f'/crops/?device={self.d.pk}').context['prefilled'])
        self.send(water_level=3)
        result = self.client.get(f'/iot/{self.d.pk}/history.csv')
        records = list(csv.DictReader(b''.join(result.streaming_content).decode().splitlines()))
        self.assertEqual([r['crop'] for r in records], ['Rice', 'Wheat'])
        self.assertEqual(records[0]['nitrogen'], '74')

    @patch('apps.iot.field.recommend', return_value={'crop': 'Wheat', 'source': 'soil-ml'})
    def test_automatic_ranking_and_fertilizer(self, recommend):
        self.send(**self.soil)
        page = self.client.get('/iot/')
        self.assertContains(page, 'Rice · Fertilizer planning')
        self.assertContains(page, 'Wheat · Fertilizer planning')
        self.assertContains(page, 'Phosphorus rated low')
        self.assertEqual(recommend.call_args.args[0]['soil_type'], 'Loamy')
        form = self.client.get(f'/crops/?mode=soil&device={self.d.pk}').context['form']
        self.assertEqual(form.initial['ph'], 6.3)
        self.assertEqual(form.initial['nitrogen'], 74)
        self.rice.refresh_from_db()
        self.assertEqual(self.rice.current_crop, 'Rice')
        self.send(soil_moisture=30)
        self.client.get('/iot/')
        self.assertEqual(recommend.call_count, 1)

    def test_invalid_measurements(self):
        for data in (dict(ph=15), dict(nitrogen=-8), dict(potassium=True), dict(phosphorus=1e20),
                     dict(soil_type=''), dict(npk_unit='unverified'), dict(ratings={'ph':'good'}),
                     dict(insect='bad')):
            self.assertEqual(self.send(**data).status_code, 400)
        self.assertEqual(self.d.readings.count(), 0)

    def test_texture_and_partial_reports(self):
        data = self.soil.copy()
        data.pop('soil_type')
        self.assertEqual(self.send(**data, texture=dict(sand=40, silt=40, clay=20)).status_code, 201)
        self.send(water_level=23)
        form = self.client.get(f'/crops/?device={self.d.pk}').context['form']
        self.assertEqual(form.initial['soil_type'], 'Loam')
        self.assertEqual(form.initial['nitrogen'], 74)
        self.assertEqual(self.send(texture=dict(sand=50, silt=40, clay=40)).status_code, 400)
        self.assertEqual(self.send(texture=dict(sand=10, silt=30, clay=60)).status_code, 201)
        self.assertEqual(self.d.readings.first().soil['soil_type'], 'Clay')

    def test_plant_observation_without_probe_and_acknowledgement(self):
        self.d.rover = True
        self.d.save()
        scan = dict(row=5, batch=2, plants=[dict(insect='bee'), dict(pest=True),
                                           dict(disease=False), dict(moisture=30, insect='swarm')])
        self.assertEqual(self.send(scan=scan).status_code, 201)
        page = self.client.get('/iot/')
        self.assertContains(page, 'Possible swarm at row 5, plant 8')
        self.assertContains(page, 'Bee activity at row 5, plant 5')
        self.assertContains(page, 'Needs inspection')
        self.assertContains(page, 'Use moisture', count=1)
        alert = self.d.alerts.get()
        self.client.post(f'/iot/alerts/{alert.pk}/acknowledge/')
        alert.refresh_from_db()
        self.assertTrue(alert.resolved)

    def test_demo_and_field_limits(self):
        old_form = FarmForm(dict(self.attributes, name='No GPS'))
        self.assertTrue(old_form.is_valid(), old_form.errors)
        self.assertFalse(FarmForm(dict(self.attributes, name='Partial', longitude=74)).is_valid())
        self.d.demo = True
        self.d.save()
        for mode in ('normal', 'rise'):
            self.client.post(f'/iot/{self.d.pk}/simulate/', {'mode':mode})
        page = self.client.get('/iot/')
        self.assertContains(page, 'Water rising quickly')
        self.assertContains(page, 'mg/kg')
        self.assertEqual(self.d.readings.filter(simulated=True).count(), 2)

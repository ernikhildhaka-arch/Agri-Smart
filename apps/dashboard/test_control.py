from datetime import timedelta

from django.contrib.auth.models import Permission, User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import FarmerProfile
from apps.iot.models import Device, IoTReading
from apps.land.models import Farm
from .control import MENU, list_url
from .models import Bulletin, MarketPrice


class ControlTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user('operator', is_staff=True)
        cls.farmer = User.objects.create_user('grower')
        FarmerProfile.objects.create(user=cls.farmer, state='Haryana')
        cls.root = User.objects.create_superuser('manager', password='test-login-panel')
        farm = Farm.objects.create(owner=cls.farmer, area_acres=2, name='East',
                                   soil_type='Clay', irrigation_type='Drip', location='Karnal')
        for demo in (True, False):
            device = Device.objects.create(farm=farm, device_id=str(demo), demo=demo,
                                           device_name='Zone', device_type='demo' if demo else 'live')
            IoTReading.objects.create(device=device, field=farm, simulated=demo, runtime_ms=30000)

    def test_access(self):
        for user in (None, self.farmer):
            if user:
                self.client.force_login(user)
            self.assertEqual(self.client.get('/control-panel/').status_code, 302)
        self.client.force_login(self.staff)
        self.assertNotContains(self.client.get('/control-panel/'), 'Live sensor activity')
        for path in ['reports/', 'models/', 'operations/', 'auth/user/', 'iot/device/']:
            self.assertEqual(self.client.get('/control-panel/' + path).status_code, 403)
        self.staff.user_permissions.add(Permission.objects.get(codename='view_device'))
        self.assertEqual(self.client.get('/control-panel/iot/device/').status_code, 200)
        self.assertEqual(self.client.post('/control-panel/iot/device/1/change/', {}).status_code, 403)

    def test_admin_pages(self):
        self.client.post(reverse('control:login'), {'username': 'manager', 'password': 'test-login-panel'})
        response = self.client.get('/control-panel/')
        self.assertContains(response, 'Farm overview')
        self.assertEqual(response.context['samples'], 1)
        self.assertEqual(response.context['runtime'], .5)
        for model, *_ in MENU:
            self.assertEqual(self.client.get(list_url(model)).status_code, 200)
        for _, _, _, url, _ in response.context['metrics']:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        for path in ('operations/', 'models/', 'reports/', 'password_change/', 'dashboard/bulletin/add/'):
            self.assertEqual(self.client.get('/control-panel/' + path).status_code, 200)
        data = self.client.get('/control-panel/reports/?format=csv').content.splitlines()
        self.assertEqual(len(data), 8)
        self.assertTrue(data[-1].endswith(b',1,0.5'))
        self.assertNotContains(self.client.get('/admin/'), 'control.css')

    def test_dashboard_visibility(self):
        self.client.force_login(self.farmer)
        today = timezone.localdate()
        for title, state, published, date in [
            ('Local update', 'Haryana', True, today), ('Unpublished', '', False, today),
            ('Another state', 'Punjab', True, today), ('Old message', '', True, today-timedelta(days=1))
        ]:
            Bulletin.objects.create(title=title, message='Test', state=state, published=published, expires=date)
        MarketPrice.objects.create(crop='Rice', market='Test market', state='Haryana',
                                   rupees_per_quintal=2000, source='https://example.org/', published=True)
        response = self.client.get('/dashboard/')
        self.assertContains(response, 'Local update')
        self.assertContains(response, 'Test market')
        for hidden in ['Unpublished', 'Another state', 'Old message']:
            self.assertNotContains(response, hidden)

    def test_delete_account_preview_and_cascade(self):
        from django.contrib.admin.models import DELETION, LogEntry
        from apps.expenses.models import Expense
        self.client.force_login(self.root)
        Expense.objects.create(farmer=self.farmer, amount=40, category='seeds', date=timezone.localdate())
        url = reverse('control:auth_user_delete', args=[self.farmer.pk])
        listing = self.client.get(list_url(User))
        self.assertContains(listing, url)
        self.assertNotContains(listing, reverse('control:auth_user_delete', args=[self.root.pk]))
        preview = self.client.get(url)
        for label in ['Permanent deletion', 'East', 'Zone', 'grower']:
            self.assertContains(preview, label)
        self.assertTrue(User.objects.filter(pk=self.farmer.pk).exists())
        self.assertRedirects(self.client.post(url, {'post': 'yes'}), list_url(User))
        for model in [FarmerProfile, Farm, Device, IoTReading, Expense]:
            self.assertFalse(model.objects.exists())
        self.assertFalse(User.objects.filter(pk=self.farmer.pk).exists())
        self.assertTrue(LogEntry.objects.filter(user=self.root, action_flag=DELETION).exists())

    def test_self_deletion_blocked_even_in_batch(self):
        self.client.force_login(self.root)
        for site in ['control', 'admin']:
            url = reverse(site + ':auth_user_delete', args=[self.root.pk])
            self.assertEqual(self.client.post(url, {'post': 'yes'}).status_code, 403)
            data = {'action': 'delete_selected', '_selected_action': [self.farmer.pk, self.root.pk],
                    'post': 'yes'}
            result = self.client.post(reverse(site + ':auth_user_changelist'), data)
            self.assertContains(result, 'Deselect it')
            self.assertEqual(User.objects.count(), 3)

    def test_history_bulk_delete_and_farm_deletion(self):
        self.client.force_login(self.root)
        entries = list(IoTReading.objects.values_list('pk', flat=True))
        data = {'action': 'delete_selected', '_selected_action': entries}
        preview = self.client.post(list_url(IoTReading), data)
        self.assertContains(preview, 'Permanent deletion')
        self.assertEqual(IoTReading.objects.count(), 2)
        self.client.post(list_url(IoTReading), dict(data, post='yes'))
        self.assertFalse(IoTReading.objects.exists())
        farm = Farm.objects.get()
        url = reverse('control:land_farm_delete', args=[farm.pk])
        self.assertContains(self.client.get(url), 'earlier placements')
        self.client.post(url, {'post': 'yes'})
        self.assertFalse(Device.objects.exists())
        self.assertTrue(User.objects.filter(pk=self.farmer.pk).exists())

    def test_read_only_staff_cannot_delete(self):
        self.staff.user_permissions.add(Permission.objects.get(codename='view_farm'))
        self.client.force_login(self.staff)
        url = reverse('control:land_farm_delete', args=[Farm.objects.get().pk])
        self.assertNotContains(self.client.get(list_url(Farm)), url)
        self.assertEqual(self.client.post(url, {'post': 'yes'}).status_code, 403)
        self.assertTrue(Farm.objects.exists())

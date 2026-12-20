import json
from datetime import timedelta
from io import BytesIO, StringIO
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command, CommandError
from django.test import TestCase
from django.utils import timezone

from apps.accounts.models import FarmerProfile
from .directory import PORTALS
from .locations import REGIONS, resolve
from .models import Scheme
from .views import matching_guides

COMMAND = 'apps.schemes.management.commands.sync_schemes'


class SchemeDirectoryTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user('scheme-farmer')
        FarmerProfile.objects.update_or_create(user=user, defaults={'state': 'Haryana'})
        self.client.force_login(user)

    def test_region_names_and_pins(self):
        self.assertEqual(len(REGIONS), 36)
        self.assertEqual(set(PORTALS), set(REGIONS))
        for code, (en, hi, _) in REGIONS.items():
            self.assertEqual(resolve(en), [code])
            self.assertEqual(resolve(hi), [code])
            self.assertTrue(matching_guides(code, en, 'regional', '', '').exists(), en)
        for place, code in [('Karnal', '10'), ('Pune', '16'), ('411001', '16'),
                            ('१३२००१', '10'), ('194101', '41'), ('Kashipur', '39'),
                            ('Aurangabad, Bihar', '34')]:
            self.assertEqual(resolve(place), [code])

    def test_profile_location_override_and_clear(self):
        page = self.client.get('/schemes/')
        self.assertContains(page, 'Haryana horticulture subsidies')
        self.assertContains(page, 'New Farmer Registration')
        self.assertContains(page, 'https://pmkisan.gov.in/')
        self.assertNotContains(page, 'MahaDBT')
        page = self.client.get('/schemes/', {'state': 'Pune'})
        self.assertContains(page, 'MahaDBT')
        self.assertNotContains(page, 'Haryana horticulture subsidies')
        page = self.client.get('/schemes/', {'location': ''})
        self.assertEqual(page.context['page'].paginator.count, Scheme.objects.count())
        self.assertContains(page, 'page=2')

    def test_search_in_both_languages(self):
        res = self.client.get('/schemes/', {'location': 'Lucknow', 'q': 'pm kisan', 'scope': 'national'})
        self.assertContains(res, 'PM-KISAN')
        self.assertContains(res, '/search/state/Uttar%20Pradesh')
        self.client.post('/language/toggle/', {'next': '/schemes/'})
        res = self.client.get('/schemes/', {'city': 'जयपुर', 'q': 'तलाई', 'category': 'Irrigation'})
        self.assertContains(res, 'खेत तलाई अनुदान')
        self.assertContains(res, 'जमाबंदी')
        self.assertContains(res, 'ई-मित्र')
        self.assertContains(res, '/hi/search/state/Rajasthan')
        self.assertNotContains(res, 'Farm pond subsidy')

    def test_unknown_and_ambiguous_locations(self):
        res = self.client.get('/schemes/', {'location': 'Aurangabad', 'q': 'credit'})
        self.assertContains(res, 'More than one state')
        self.assertContains(res, 'location=Bihar')
        self.assertContains(res, 'location=Maharashtra')
        res = self.client.get('/schemes/', {'location': 'xyz123'})
        self.assertContains(res, 'Location not recognised')
        self.assertNotContains(res, 'Haryana horticulture subsidies')
        self.assertContains(res, 'PM-KISAN')

    def test_expiry_and_region(self):
        today = timezone.localdate()
        Scheme.objects.filter(reference='pm-kisan').update(closes_on=today)
        Scheme.objects.filter(reference='kcc').update(closes_on=today - timedelta(days=1))
        Scheme.objects.filter(reference='pmfby').update(published=False)
        res = self.client.get('/schemes/', {'location': 'Assam'})
        self.assertContains(res, 'PM-KISAN')
        self.assertNotContains(res, 'Kisan Credit Card')
        self.assertNotContains(res, 'Pradhan Mantri Fasal Bima')
        self.assertContains(res, 'Mission Organic Value Chain')
        res = self.client.get('/schemes/', {'location': 'Uttar Pradesh', 'scope': 'regional'})
        self.assertNotContains(res, 'Mission Organic Value Chain')
        self.assertContains(res, 'millets promotion')

    def test_login_required(self):
        self.client.logout()
        self.assertEqual(self.client.get('/schemes/').status_code, 302)


class SchemeImportTests(TestCase):
    def setUp(self):
        self.data = json.loads(Path(__file__).with_name('catalogue.json').read_text('utf-8'))
        self.today = timezone.localdate()
        self.row = dict(self.data[0], reference='test-guide', verified_at=self.today.isoformat())

    def run_import(self, rows, preview=False):
        output = StringIO()
        with patch(COMMAND + '.read_feed', return_value=rows):
            call_command('sync_schemes', dry_run=preview, stdout=output)
        return output.getvalue()

    def test_catalogue_format(self):
        with patch(COMMAND + '.timezone.localdate', return_value=max(
                self.today, Scheme.objects.get(reference='pm-kisan').verified_at)):
            self.assertIn('0 new, 0 updated', self.run_import(self.data, preview=True))

    def test_dry_run_idempotence_and_withdrawal(self):
        manual = Scheme.objects.create(name='Admin guide')
        self.assertIn('1 new', self.run_import([self.row], preview=True))
        self.assertFalse(Scheme.objects.filter(reference='test-guide').exists())
        self.assertIn('1 new', self.run_import([self.row]))
        self.assertIn('1 unchanged', self.run_import([self.row]))
        guide = Scheme.objects.get(reference='test-guide')
        guide.verified_at = self.today - timedelta(days=1)
        guide.save()
        self.assertIn('1 updated', self.run_import([dict(self.row, published=False)]))
        guide.refresh_from_db()
        self.assertFalse(guide.published)
        self.assertTrue(Scheme.objects.filter(pk=manual.pk, published=True).exists())
        self.assertTrue(Scheme.objects.filter(reference='pm-kisan').exists())

    def test_invalid_batch_leaves_db_intact(self):
        for change in [{'apply_url': 'https://pmkisan.gov.in.example.com/login'},
                       {'official_url': 'http://pmkisan.gov.in/'}, {'hi': {}},
                       {'state': 'not a state'}, {'published': 'true'}, {'closes_on': 'yesterday'},
                       {'reference': 'test-guide'}]:
            invalid = dict(self.row, reference='test-invalid')
            invalid.update(change)
            with self.assertRaises(CommandError):
                self.run_import([self.row, invalid])
        self.assertFalse(Scheme.objects.filter(reference='test-guide').exists())

    @patch.dict('os.environ', SCHEMES_FEED_URL='https://adapter.example.org/feed',
                SCHEMES_FEED_TOKEN='sample')
    @patch(COMMAND + '.build_opener')
    def test_remote_feed(self, opener):
        client = opener.return_value
        client.open.return_value = BytesIO(json.dumps([self.row]).encode())
        call_command('sync_schemes', stdout=StringIO())
        request = client.open.call_args.args[0]
        self.assertEqual(request.get_header('Authorization'), 'Bearer sample')
        self.assertTrue(Scheme.objects.filter(reference='test-guide').exists())

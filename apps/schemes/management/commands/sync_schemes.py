"""Import reviewed bilingual guides from a file or an authorised HTTPS adapter."""
import json
import os
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import URLValidator
from django.db import transaction
from django.utils import timezone

from apps.schemes.directory import CATEGORIES, FIELDS, STATE_NAMES
from apps.schemes.models import Scheme

MAX_BYTES = 16 * 1024 * 1024
REQUIRED = {'reference', 'state', 'category', 'hi', 'official_url', 'verified_at', *FIELDS}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def read_feed(path):
    if path:
        stream = Path(path).open('rb')
    else:
        url = os.environ.get('SCHEMES_FEED_URL')
        if not url:
            raise CommandError('Provide --file or configure SCHEMES_FEED_URL. See docs/SCHEMES.md.')
        URLValidator(schemes=['https'])(url)
        headers = {'Accept': 'application/json'}
        token = os.environ.get('SCHEMES_FEED_TOKEN')
        if token:
            headers['Authorization'] = 'Bearer ' + token
        stream = build_opener(NoRedirect).open(Request(url, headers=headers), timeout=20)
    with stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise CommandError('Feed exceeds 16 MiB.')
    return json.loads(data.decode('utf-8-sig'))


def parse_guide(row):
    if not isinstance(row, dict) or not REQUIRED <= row.keys():
        raise ValueError('Missing required guide fields.')
    if row.keys() - REQUIRED - {'apply_url', 'published', 'closes_on'}:
        raise ValueError('Unexpected field.')
    if not isinstance(row['hi'], dict) or set(row['hi']) != set(FIELDS):
        raise ValueError('Expected all five Hindi fields.')
    for text in [*(row[k] for k in FIELDS), *row['hi'].values(), row['reference']]:
        if not isinstance(text, str) or not text.strip() or len(text) > 6000:
            raise ValueError('Invalid text or reference.')
    if row['state'] and row['state'] not in STATE_NAMES:
        raise ValueError('Unknown state.')
    if row['category'] not in CATEGORIES or not isinstance(row.get('published', True), bool):
        raise ValueError('Invalid category or publication status.')
    for link in (row['official_url'], row.get('apply_url') or row['official_url']):
        URLValidator(schemes=['https'])(link)
        parts = urlsplit(link)
        if parts.username is not None or not parts.hostname.endswith(('.gov.in', '.nic.in')):
            raise ValueError('Expected an official government link.')
    fields = dict(row, description=row['benefits'])
    fields['verified_at'] = date.fromisoformat(row['verified_at'])
    if fields['verified_at'] > timezone.localdate():
        raise ValueError('Review date is in the future.')
    if row.get('closes_on') is not None:
        fields['closes_on'] = date.fromisoformat(row['closes_on'])
    record = Scheme(**fields)
    record.full_clean(validate_unique=False)
    return record


class Command(BaseCommand):
    help = 'Validate and merge reviewed government scheme guides.'

    def add_arguments(self, parser):
        parser.add_argument('--file', help='Use a local UTF-8 JSON file instead of the feed')
        parser.add_argument('--dry-run', action='store_true', help='Preview counts without writing')

    def handle(self, *args, **options):
        try:
            data = read_feed(options['file'])
        except (OSError, ValueError, ValidationError) as exc:
            raise CommandError('Could not read scheme feed. Check file, HTTPS adapter and access.') from exc
        if not isinstance(data, list) or not data:
            raise CommandError('Expected a nonempty JSON array of guides.')
        pending = {}
        for number, row in enumerate(data, 1):
            try:
                guide = parse_guide(row)
                if guide.reference in pending:
                    raise ValueError('Duplicate reference.')
                pending[guide.reference] = guide
            except (TypeError, ValueError, ValidationError) as exc:
                raise CommandError(f'Invalid guide {number}: {exc}') from exc

        created = updated = skipped = 0
        with transaction.atomic():
            current = Scheme.objects.select_for_update().in_bulk(pending, field_name='reference')
            for key, guide in pending.items():
                previous = current.get(key)
                if previous is None:
                    created += 1
                    if not options['dry_run']:
                        guide.save(force_insert=True)
                elif previous.verified_at and previous.verified_at >= guide.verified_at:
                    skipped += 1
                else:
                    updated += 1
                    if not options['dry_run']:
                        fields = (REQUIRED - {'reference'}) | {'apply_url', 'published', 'closes_on', 'description'}
                        Scheme.objects.filter(pk=previous.pk).update(**{k: getattr(guide, k) for k in fields})
        label = 'Preview' if options['dry_run'] else 'Completed'
        self.stdout.write(f'{label}: {created} new, {updated} updated, {skipped} unchanged.')

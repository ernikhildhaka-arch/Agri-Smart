"""Rebuild the compact location index from the two GeoNames India exports."""
import gzip
import json
import re
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile

from django.core.management.base import BaseCommand, CommandError

from apps.schemes.locations import REGIONS, normalize


def rows(path):
    with ZipFile(path) as archive, archive.open('IN.txt') as lines:
        for raw in lines:
            yield raw.decode('utf-8').rstrip('\r\n').split('\t')


class Command(BaseCommand):
    help = 'Rebuild the offline GeoNames lookup. See docs/SCHEMES.md for attribution and files.'

    def add_arguments(self, parser):
        parser.add_argument('postal')
        parser.add_argument('places')

    def handle(self, *args, **options):
        names, major = defaultdict(set), defaultdict(set)
        for fields in rows(options['postal']):
            pin, place, code, district, area = (fields[i] for i in (1, 2, 4, 5, 7))
            if code == '12' and normalize(district) in ('leh', 'kargil', 'lehladakh'):
                code = '41'
            if code not in REGIONS:
                raise CommandError(f'Unknown postal region {code}')
            for alias in (pin, place, area):
                if normalize(alias):
                    names[normalize(alias)].add(code)
            if district:
                major[normalize(district)].add(code)
        for fields in rows(options['places']):
            code = fields[10]
            if fields[6] != 'P' or code not in REGIONS:
                continue
            if int(fields[14] or 0) < 10000 and not fields[7].startswith('PPLA'):
                continue
            aliases = [fields[1], fields[2]]
            aliases.extend(s for s in fields[3].split(',') if re.fullmatch(r'[ऀ-ॿ ]+', s))
            for alias in aliases:
                if normalize(alias):
                    major[normalize(alias)].add(code)
        names.update(major)
        if set().union(*names.values()) != REGIONS.keys():
            raise CommandError('Missing states or union territories.')
        output = Path(__file__).parents[2] / 'places.json.gz'
        data = {k: sorted(v) for k, v in names.items()}
        output.write_bytes(gzip.compress(json.dumps(data, sort_keys=True, ensure_ascii=False,
                                                   separators=(',', ':')).encode(), mtime=0))
        self.stdout.write(f'Indexed {len(data)} place names and PINs.')

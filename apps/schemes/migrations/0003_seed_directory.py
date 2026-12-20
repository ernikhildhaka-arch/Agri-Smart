"""Install the initial reviewed snapshot without changing administrator entries."""
import json
from pathlib import Path

from django.db import migrations


def load_guides(apps, schema_editor):
    Scheme = apps.get_model('schemes', 'Scheme')
    records = json.loads(Path(__file__).parents[1].joinpath('catalogue.json').read_text('utf-8'))
    objects = Scheme.objects.using(schema_editor.connection.alias)
    for row in records:
        objects.get_or_create(reference=row['reference'],
                              defaults={**row, 'description': row['benefits']})


class Migration(migrations.Migration):
    dependencies = [('schemes', '0002_directory')]
    operations = [migrations.RunPython(load_guides, migrations.RunPython.noop)]

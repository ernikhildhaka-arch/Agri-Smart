from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('schemes', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='scheme',
            name='apply_url',
            field=models.URLField(blank=True, max_length=600),
        ),
        migrations.AddField(
            model_name='scheme',
            name='closes_on',
            field=models.DateField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='scheme',
            name='documents',
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name='scheme',
            name='hi',
            field=models.JSONField(blank=True, default=dict, help_text='Hindi name, benefits, eligibility, documents and steps'),
        ),
        migrations.AddField(
            model_name='scheme',
            name='published',
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name='scheme',
            name='reference',
            field=models.SlugField(blank=True, help_text='Stable import ID. Leave blank for manually managed entries.', max_length=80, null=True, unique=True),
        ),
        migrations.AddField(
            model_name='scheme',
            name='steps',
            field=models.TextField(blank=True),
        ),
        migrations.AlterField(
            model_name='scheme',
            name='official_url',
            field=models.URLField(blank=True, max_length=600),
        ),
        migrations.AlterField(
            model_name='scheme',
            name='state',
            field=models.CharField(blank=True, help_text='Leave blank for central schemes', max_length=100),
        ),
    ]

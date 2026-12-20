from django.db import models


class Scheme(models.Model):
    reference = models.SlugField(max_length=80, unique=True, null=True, blank=True,
                                 help_text='Stable import ID. Leave blank for manually managed entries.')
    name = models.CharField(max_length=180)
    description = models.TextField()
    state = models.CharField(max_length=100, blank=True, help_text='Leave blank for central schemes')
    eligibility = models.TextField()
    benefits = models.TextField()
    documents = models.TextField(blank=True)
    steps = models.TextField(blank=True)
    official_url = models.URLField(max_length=600, blank=True)
    apply_url = models.URLField(max_length=600, blank=True)
    category = models.CharField(max_length=80, blank=True)
    min_land_acres = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    crop = models.CharField(max_length=100, blank=True)
    verified_at = models.DateField(null=True, blank=True)
    closes_on = models.DateField(null=True, blank=True)
    published = models.BooleanField(default=True)
    hi = models.JSONField(default=dict, blank=True, help_text='Hindi name, benefits, eligibility, documents and steps')

    class Meta:
        indexes = [models.Index(fields=['state', 'category'])]

    def __str__(self):
        return self.name

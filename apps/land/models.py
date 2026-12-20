from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator

class Farm(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='farms')
    name = models.CharField(max_length=120)
    area_acres = models.DecimalField(max_digits=8, decimal_places=2)
    soil_type = models.CharField(max_length=80)
    irrigation_type = models.CharField(max_length=80)
    location = models.CharField(max_length=180)
    current_crop = models.CharField(max_length=100, blank=True)
    latitude = models.FloatField(null=True, blank=True, validators=[MinValueValidator(-90), MaxValueValidator(90)])
    longitude = models.FloatField(null=True, blank=True, validators=[MinValueValidator(-180), MaxValueValidator(180)])
    radius_m = models.PositiveIntegerField(null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(10000)])
    water_limit = models.PositiveSmallIntegerField(default=80, validators=[MinValueValidator(1), MaxValueValidator(100)])
    rise_limit = models.PositiveSmallIntegerField(default=10, validators=[MinValueValidator(1), MaxValueValidator(100)])
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: indexes = [models.Index(fields=['owner', 'name'])]
    def __str__(self): return f'{self.name} ({self.area_acres} acres)'

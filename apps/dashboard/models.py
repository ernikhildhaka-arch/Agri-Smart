from django.db import models
from django.utils import timezone


class Bulletin(models.Model):
    title = models.CharField(max_length=120)
    message = models.TextField()
    title_hi = models.CharField(max_length=120, blank=True)
    message_hi = models.TextField(blank=True)
    state = models.CharField(max_length=100, blank=True, help_text='Leave blank for all farmers.')
    published = models.BooleanField(default=False)
    expires = models.DateField()

    def __str__(self):
        return self.title


class MarketPrice(models.Model):
    market = models.CharField(max_length=120)
    state = models.CharField(max_length=100)
    crop = models.CharField(max_length=80)
    rupees_per_quintal = models.DecimalField(max_digits=10, decimal_places=2)
    date = models.DateField(default=timezone.localdate)
    source = models.URLField()
    published = models.BooleanField(default=False)

    class Meta:
        ordering = ['-date', '-pk']
        constraints = [models.UniqueConstraint(fields=['market', 'state', 'crop', 'date'],
                                               name='unique_market_crop_day')]

    def __str__(self):
        return f'{self.crop} · {self.market}'

class ContactMessage(models.Model):
    name = models.CharField(max_length=120)
    email = models.EmailField()
    subject = models.CharField(max_length=160, blank=True)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-created_at']
    def __str__(self):
        return f'{self.name}: {self.subject or "Contact request"}'

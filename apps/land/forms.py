from django import forms
from .models import Farm


class FarmForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.is_bound:
            self.data = self.data.copy()
            for field in ('water_limit', 'rise_limit'):
                self.data.setdefault(self.add_prefix(field), getattr(self.instance, field))

    class Meta:
        model = Farm
        fields = ('name', 'area_acres', 'soil_type', 'irrigation_type', 'location', 'current_crop',
                  'water_limit', 'rise_limit', 'latitude', 'longitude', 'radius_m')
        widgets = {'area_acres': forms.NumberInput(attrs={'min': '0.01', 'step': '0.01'})}
        labels = {'water_limit': 'High field water alert (% of probe range)',
                  'rise_limit': 'Rapid rise alert (percentage points in 5 minutes)',
                  'latitude': 'Field centre latitude (optional)', 'longitude': 'Field centre longitude (optional)',
                  'radius_m': 'GPS matching radius in metres (optional)'}
        help_texts = {'water_limit': 'Dashboard alert only. The ESP relay uses its own cutoff.',
                      'radius_m': 'For automatic matching, enter all three GPS fields. Avoid overlapping zones.'}

    def clean(self):
        data = super().clean()
        gps = [data.get(k) is not None for k in ('latitude', 'longitude', 'radius_m')]
        if any(gps) and not all(gps):
            for name in ('latitude', 'longitude', 'radius_m'):
                if data.get(name) is None and name not in self.errors:
                    self.add_error(name, 'Complete all three GPS settings or leave them all empty.')
        return data

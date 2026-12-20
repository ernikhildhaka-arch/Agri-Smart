from django import forms
from .models import Recommendation


class RecommendationForm(forms.ModelForm):
    region = forms.CharField(max_length=100, help_text='North, South, East, West or Central')
    season = forms.CharField(max_length=60, help_text='Kharif, Rabi or Zaid')
    irrigation_type = forms.CharField(max_length=60, help_text='Canal, Drip, Rainfed or Sprinkler')
    nitrogen = forms.FloatField(min_value=0)
    phosphorus = forms.FloatField(min_value=0)
    potassium = forms.FloatField(min_value=0)
    ph = forms.FloatField(min_value=0, max_value=14, label='Soil pH')
    moisture = forms.FloatField(min_value=0, max_value=100, label='Soil moisture (%)')
    temperature = forms.FloatField(min_value=-50, max_value=70, label='Air temperature (°C)')
    humidity = forms.FloatField(min_value=0, max_value=100, label='Humidity (%)')
    rainfall = forms.FloatField(min_value=0, help_text='Training values span ~200–3000. Period and units unverified.')

    class Meta:
        model = Recommendation
        fields = ('nitrogen','phosphorus','potassium','ph','moisture','soil_type',
                  'temperature','humidity','rainfall','region','season','irrigation_type')
        help_texts = {'soil_type': 'Clay, Loamy, Sandy or Silt'}


class SoilOnlyForm(RecommendationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for key in ('temperature', 'humidity', 'rainfall', 'region', 'season', 'irrigation_type'):
            self.fields.pop(key)

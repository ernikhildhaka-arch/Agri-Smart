from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, render
from apps.iot.models import Device
from apps.iot.field import expired, last_soil_sample, soil_inputs
from .forms import RecommendationForm, SoilOnlyForm
from .services import recommend


@login_required
def create(request):
    initial = {}
    device = None
    reading = None
    if request.GET.get('device', '').isdigit():
        device = get_object_or_404(Device, pk=request.GET['device'], farm__owner=request.user)
        readings = device.readings.filter(simulated=device.demo, field=device.farm)
        if device.rover and request.GET.get('plant') in ('0', '1', '2', '3') and request.GET.get('scan', '').isdigit():
            reading = get_object_or_404(readings, pk=request.GET['scan'], scan__isnull=False)
            plant = reading.scan['plants'][int(request.GET['plant'])]
            initial = dict(moisture=plant.get('moisture'), soil_type=device.farm.soil_type,
                           irrigation_type=device.farm.irrigation_type)
        elif not device.rover:
            reading = last_soil_sample(readings)
        if not device.rover and not expired(reading) and reading.reason != 'fault':
            initial = dict(soil_inputs(reading, device.farm), temperature=reading.temperature,
                           humidity=reading.humidity,
                           irrigation_type=device.farm.irrigation_type)
    soil_only = request.GET.get('mode') == 'soil'
    form_type = SoilOnlyForm if soil_only else RecommendationForm
    form = form_type(request.POST or None, initial=initial)
    if request.method == 'POST' and form.is_valid():
        features = form.cleaned_data
        outcome = recommend(features)
        item = form.save(commit=False)
        item.farmer = request.user
        item.crop = outcome['crop']
        item.confidence = outcome['confidence']
        item.source = ('demo-' if device and device.demo else '') + outcome['source']
        if outcome['source'] != 'unavailable':
            item.save()
        return render(request, 'crop_recommendation/result.html',
                      {'recommendation': item, 'outcome': outcome, 'inputs': features.items()})
    return render(request, 'crop_recommendation/form.html',
                  {'form': form, 'device': device, 'prefilled': bool(initial), 'reading': reading,
                   'soil_only': soil_only})

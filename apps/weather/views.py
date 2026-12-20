from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from apps.land.models import Farm
from .services import get_weather

@login_required
def overview(request):
    farm = Farm.objects.filter(owner=request.user).first()
    profile = getattr(request.user, 'farmer_profile', None)
    location = request.GET.get('location') or (farm.location if farm and farm.location else '') or (profile.district if profile and profile.district else '') or (profile.state if profile and profile.state else '') or 'Delhi'
    return render(request, 'weather/overview.html', {'weather': get_weather(location), 'farm': farm})

from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.db.models.functions import TruncMonth
import json
from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import redirect, render
from apps.expenses.models import Expense
from apps.land.models import Farm
from apps.crop_recommendation.models import Recommendation
from .forms import ContactForm
from .language import display, hindi
from django.utils.formats import date_format
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

def landing(request):
    return render(request, 'public/landing.html')

@require_POST
def toggle_language(request):
    language = 'en' if hindi() else 'hi'
    request.session['site_language'] = language
    target = request.POST.get('next', '')
    if not url_has_allowed_host_and_scheme(target, {request.get_host()}, require_https=request.is_secure()):
        target = 'dashboard:landing'
    response = redirect(target)
    response.set_cookie('agri_language', language, max_age=31536000, samesite='Lax', httponly=True)
    return response

def about(request):
    return render(request, 'public/about.html')

def contact(request):
    form = ContactForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Thank you — your message has been received.')
        return redirect('dashboard:contact')
    return render(request, 'public/contact.html', {'form': form})

def privacy(request):
    return render(request, 'public/legal.html', {'page_title': 'Privacy Policy', 'sections': [('What we collect', 'We collect only the account, farm, and planning information you choose to enter.'), ('How we use it', 'Your information is used to operate your personal farm workspace and improve your requests.'), ('Your control', 'You can update your profile and remove private farm records from your workspace.')]})

def terms(request):
    return render(request, 'public/legal.html', {'page_title': 'Terms & Conditions', 'sections': [('Informational service', 'Recommendations and estimates are decision-support information, not a replacement for advice from local agricultural experts.'), ('Your responsibility', 'You are responsible for validating field inputs and decisions before acting on them.'), ('Availability', 'Features that rely on models, providers, schemes, or devices may be unavailable or operate in clearly marked development mode.')]})

def guide(request):
    return render(request, 'public/guide.html')

@login_required
def home(request):
    from django.db.models import Q
    from django.utils import timezone
    from .models import Bulletin, MarketPrice
    state = getattr(getattr(request.user, 'farmer_profile', None), 'state', '')
    today = timezone.localdate()
    notices = Bulletin.objects.filter(Q(state='') | Q(state__iexact=state),
                                      published=True, expires__gte=today).order_by('-pk')
    prices = MarketPrice.objects.filter(published=True, date__lte=today)
    if state:
        prices = prices.filter(state__iexact=state)
    farms=Farm.objects.filter(owner=request.user); expenses=Expense.objects.filter(farmer=request.user); recent=expenses[:5]; latest=Recommendation.objects.filter(farmer=request.user).first()
    category_rows = expenses.values('category').annotate(total=Sum('amount')).order_by('category')
    month_rows = expenses.annotate(month=TruncMonth('date')).values('month').annotate(total=Sum('amount')).order_by('month')
    chart_data = {'category': {'labels': [display(row['category'].title()) for row in category_rows], 'values': [float(row['total']) for row in category_rows]}, 'monthly': {'labels': [date_format(row['month'], 'M Y') for row in month_rows], 'values': [float(row['total']) for row in month_rows]}}
    return render(request,'dashboard/home.html',{'notices': notices, 'prices': prices[:6], 'farm_count':farms.count(),'land_area':farms.aggregate(v=Sum('area_acres'))['v'] or 0,'recent_expenses':recent,'expense_total':expenses.aggregate(v=Sum('amount'))['v'] or 0,'latest':latest,'season':'Kharif / Rabi — set recommendations per local conditions','chart_data':json.dumps(chart_data)})

@login_required
def download_report(request):
    from .reports import generate_farm_report
    from apps.weather.services import get_weather
    farms = Farm.objects.filter(owner=request.user)
    expenses = Expense.objects.filter(farmer=request.user)
    recommendations = Recommendation.objects.filter(farmer=request.user)
    farm = farms.first()
    profile = getattr(request.user, 'farmer_profile', None)
    location = (farm.location if farm and farm.location else '') or (profile.district if profile and profile.district else '') or 'Delhi'
    weather_data = get_weather(location)
    try:
        pdf_bytes = generate_farm_report(request.user, farms, expenses, recommendations, weather_data)
    except FileNotFoundError:
        if not hindi():
            raise
        messages.error(request, 'रिपोर्ट के लिए देवनागरी फ़ॉन्ट उपलब्ध नहीं है। व्यवस्थापक से संपर्क करें।')
        return redirect('dashboard:home')
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="AGRI_SMART_Farm_Report_{request.user.username}.pdf"'
    return response

from urllib.parse import quote

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Case, Q, When
from django.shortcuts import render
from django.utils import timezone

from apps.dashboard.language import hindi
from .directory import CATEGORIES, FIELDS, NORTH_EAST, PORTALS, STATE_NAMES
from .locations import REGIONS, resolve
from .models import Scheme


def location_query(request):
    for key in ('location', 'city', 'state'):
        if key in request.GET:
            return request.GET[key][:100].strip()
    profile = getattr(request.user, 'farmer_profile', None)
    return (getattr(profile, 'state', '') or getattr(profile, 'district', '') or '').strip()


def matching_guides(code, location, scope, category, keyword):
    today = timezone.localdate()
    guides = Scheme.objects.filter(published=True).filter(
        Q(closes_on=None) | Q(closes_on__gte=today)
    )
    if code:
        area = Q(state__iexact=REGIONS[code][0])
        if code in NORTH_EAST:
            area |= Q(state='North East')
        guides = guides.filter(area | Q(state=''))
    elif location:
        guides = guides.filter(state='')
    if scope == 'national':
        guides = guides.filter(state='')
    elif scope == 'regional':
        guides = guides.exclude(state='')
    if category:
        guides = guides.filter(category=category)
    for term in keyword.replace('-', ' ').split()[:8]:
        query = Q(reference__icontains=term) | Q(description__icontains=term) | Q(crop__icontains=term)
        for key in ('name', 'benefits', 'eligibility'):
            query |= Q(**{key + '__icontains': term}) | Q(**{'hi__' + key + '__icontains': term})
        guides = guides.filter(query)
    priority = Case(When(state='', then=int(bool(code))), default=int(not code))
    popular = Case(When(reference='pm-kisan', then=0), When(reference='pmfby', then=1),
                   When(reference='kcc', then=2), default=3)
    return guides.order_by(priority, popular, 'name', 'pk')


def guide_card(scheme, hi):
    translations = scheme.hi if hi and isinstance(scheme.hi, dict) else {}
    card = {key: translations.get(key) or getattr(scheme, key) for key in FIELDS}
    card['description'] = translations.get('description') or scheme.description
    if scheme.description == scheme.benefits:
        card['description'] = ''
    card['state'] = STATE_NAMES.get(scheme.state, scheme.state) if hi else scheme.state
    card['category'] = CATEGORIES.get(scheme.category, scheme.category) if hi else scheme.category
    card['record'] = scheme
    return card


@login_required
def list_schemes(request):
    hi = hindi()
    location = location_query(request)
    codes = resolve(location)
    code = codes[0] if len(codes) == 1 else None
    keyword = request.GET.get('q', '')[:120].strip()
    category = request.GET.get('category', '')
    if category not in CATEGORIES:
        category = ''
    scope = request.GET.get('scope', '')
    guides = matching_guides(code, location, scope, category, keyword)
    page = Paginator(guides, 12).get_page(request.GET.get('page'))
    labels = {k: v[int(hi)] for k, v in REGIONS.items()}
    directory = 'https://www.myscheme.gov.in' + ('/hi' if hi else '') + '/search'
    state_directory = ''
    if code:
        slug = 'Dadra & Nagar Haveli and Daman & Diu' if code == '52' else REGIONS[code][0]
        state_directory = directory + '/state/' + quote(slug)
    return render(request, 'schemes/list.html', {
        'hi': hi, 'location': location, 'state': labels.get(code),
        'regions': sorted(labels.values()), 'choices': [labels[k] for k in codes if not code],
        'scope': scope, 'category': category, 'keyword': keyword,
        'categories': [(k, v if hi else k) for k, v in CATEGORIES.items()],
        'page': page, 'schemes': [guide_card(row, hi) for row in page],
        'directory': directory, 'portal': PORTALS.get(code),
        'state_directory': state_directory,
    })

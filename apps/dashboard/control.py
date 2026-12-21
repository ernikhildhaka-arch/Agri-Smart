"""Staff workspace. Reuse Django's permissions, forms, CSRF and change history."""
import csv
import os
from datetime import timedelta
from io import StringIO

from django.conf import settings
from django.contrib import admin, messages
from django.contrib.admin.models import LogEntry
from django.contrib.auth.admin import GroupAdmin, UserAdmin
from django.contrib.auth.models import Group, User
from django.core.exceptions import PermissionDenied
from django.core.management import call_command, CommandError
from django.db.models import Count, F, OuterRef, Q, Sum
from django.db.models.functions import TruncDate
from django.http import HttpResponse
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html

from apps.accounts.models import FarmerProfile
from apps.crop_recommendation.models import Recommendation
from apps.expenses.models import Expense
from apps.iot.models import Device, IoTAlert, IoTReading
from apps.iot.vision import MODEL_PATH
from apps.land.forms import FarmForm
from apps.land.models import Farm
from apps.schemes.admin import SchemeAdmin
from apps.schemes.models import Scheme
from apps.weather.services import get_weather
from .models import Bulletin, ContactMessage, MarketPrice


def list_url(model):
    return reverse('control:' + model._meta.label_lower.replace('.', '_') + '_changelist')


def summary(days):
    today = timezone.localdate()
    start = today - timedelta(days=days - 1)
    farms = Farm.objects.all()
    farmers = User.objects.filter(is_staff=False, is_superuser=False)
    alerts = IoTAlert.objects.filter(resolved=False, device__demo=False)
    devices = Device.objects.filter(demo=False)
    online = devices.filter(last_seen__gte=timezone.now() - timedelta(seconds=45)).count()
    guides = Scheme.objects.filter(published=True).filter(Q(closes_on=None) | Q(closes_on__gte=today))
    readings = IoTReading.objects.filter(simulated=False, timestamp__date__gte=start)
    totals = {row['day']: row for row in readings.annotate(day=TruncDate('timestamp'))
              .values('day').annotate(samples=Count('id'), runtime=Sum('runtime_ms')).order_by()}
    bars = []
    for number in range(days):
        date = start + timedelta(days=number)
        row = totals.get(date, {})
        bars.append({'date': date, 'count': row.get('samples', 0),
                     'minutes': round(row.get('runtime', 0) / 60000, 2)})
    expenses = Expense.objects.filter(date__range=(start, today))
    crops = Recommendation.objects.exclude(source__startswith='demo-').values('crop').annotate(
        total=Count('id')).order_by('-total')[:5]
    states = FarmerProfile.objects.filter(user__is_staff=False).exclude(state='').values(
        'state').annotate(total=Count('id')).order_by('-total')[:5]
    return {
        'metrics': [
            ('Farmers', farmers.count(), f'{farmers.filter(is_active=True).count()} active accounts',
             list_url(User) + '?is_staff__exact=0', 'people'),
            ('Farms', farms.count(), f"{farms.aggregate(a=Sum('area_acres'))['a'] or 0:,.2f} acres",
             list_url(Farm), 'farm'),
            ('Live devices', devices.count(), f'{online} reporting within 45s',
             list_url(Device) + '?demo__exact=0', 'radio'),
            ('Open alerts', alerts.count(), f"{alerts.filter(severity='high').count()} high priority",
             list_url(IoTAlert) + '?resolved__exact=0&device__demo__exact=0', 'bell'),
        ],
        'days': days, 'bars': bars, 'samples': readings.count(),
        'runtime': round(sum(row['runtime'] for row in totals.values()) / 60000, 1),
        'expenses': expenses.aggregate(total=Sum('amount'))['total'] or 0,
        'crops': crops, 'states': states, 'guides': guides.count(),
        'alerts': alerts.select_related('device', 'field').order_by('-created_at')[:5],
        'activity': LogEntry.objects.select_related('user').order_by('-action_time')[:5],
        'devices': devices.select_related('farm').order_by('-last_seen')[:5],
        'demo_count': Device.objects.filter(demo=True).count(),
        'contact_count': ContactMessage.objects.count(),
    }


class ControlPanel(admin.AdminSite):
    site_header = 'Agri Smart AI'
    site_title = 'Farm administration'
    index_title = 'Overview'
    site_url = '/dashboard/'
    index_template = 'control/overview.html'

    def get_urls(self):
        return [
            path('operations/', self.admin_view(self.operations), name='operations'),
            path('models/', self.admin_view(self.models_page), name='models'),
            path('reports/', self.admin_view(self.reports), name='reports'),
        ] + super().get_urls()

    def each_context(self, request):
        context = super().each_context(request)
        links = []
        if self.has_permission(request):
            links.append(('Overview', reverse('control:index'), 'grid'))
            if request.user.is_superuser:
                links += [('Field operations', reverse('control:operations'), 'radio'),
                          ('AI & datasets', reverse('control:models'), 'chart'),
                          ('Reports', reverse('control:reports'), 'book')]
            for model, label, icon in MENU:
                if self.get_model_admin(model).has_view_or_change_permission(request):
                    links.append((label, list_url(model), icon))
        context.update(control_panel=True, control_links=links)
        return context

    def index(self, request, extra_context=None):
        data = {}
        if request.user.is_superuser:
            data = summary(30 if request.GET.get('days') == '30' else 7)
        return super().index(request, {**data, **(extra_context or {})})

    def page(self, request, template, title, **data):
        request.current_app = self.name
        return TemplateResponse(request, 'control/' + template + '.html',
                                {**self.each_context(request), 'title': title, **data})

    def operations(self, request):
        if not request.user.is_superuser:
            raise PermissionDenied
        farms = Farm.objects.select_related('owner').order_by('name')
        key = request.GET.get('farm', '')
        farm = farms.filter(pk=int(key)).first() if key.isdecimal() and len(key) <= 12 else None
        location = (request.GET.get('location') or (farm.location if farm else ''))[:100].strip()
        devices = Device.objects.select_related('farm').order_by('-last_seen')
        if farm:
            devices = devices.filter(farm=farm)
        latest = IoTReading.objects.filter(device=OuterRef('pk'), field=OuterRef('farm_id'),
                                           simulated=OuterRef('demo')).order_by('-timestamp', '-id')
        devices = list(devices.annotate(
            latest_id=latest.values('pk')[:1],
            open_count=Count('alerts', filter=Q(alerts__field_id=F('farm_id'), alerts__resolved=False)),
        )[:100])
        samples = IoTReading.objects.in_bulk([d.latest_id for d in devices if d.latest_id])
        rows = [(d, samples.get(d.latest_id), d.open_count) for d in devices]
        return self.page(request, 'operations', 'Field operations', farms=farms, farm=farm,
                         rows=rows, location=location, weather=get_weather(location) if location else None,
                         stale=timezone.now() - timedelta(seconds=45))

    def models_page(self, request):
        if not request.user.is_superuser:
            raise PermissionDenied
        crop_path = settings.BASE_DIR / os.getenv('ML_MODEL_PATH', 'ml_models/crop_recommendation/model.pkl')
        report = ''
        if request.method == 'POST':
            output = StringIO()
            try:
                call_command('train_crops', stdout=output)
                report = output.getvalue()
            except (CommandError, ValueError, OSError):
                messages.error(request, 'Evaluation failed. Check the crop dataset and training dependencies.')
        files = [('Crop classifiers', crop_path), ('Leaf classifier', MODEL_PATH),
                 ('Crop training data', settings.BASE_DIR / 'data/crop_remmendation_dataset.csv')]
        return self.page(request, 'models', 'AI & datasets', report=report,
                         files=[(name, file.name, file.stat().st_size if file.is_file() else None)
                                for name, file in files],
                         sources=Recommendation.objects.values('source').annotate(
                             total=Count('id')).order_by('-total'),
                         services=[('Weather', bool(settings.OPENWEATHER_API_KEY)),
                                   ('Gemini', bool(settings.AI_API_KEY)),
                                   ('Scheme feed', bool(os.getenv('SCHEMES_FEED_URL')))])

    def reports(self, request):
        if not request.user.is_superuser:
            raise PermissionDenied
        data = summary(30 if request.GET.get('days') == '30' else 7)
        if request.GET.get('format') == 'csv':
            response = HttpResponse(content_type='text/csv', headers={
                'Content-Disposition': 'attachment; filename="field-activity.csv"'})
            writer = csv.writer(response)
            writer.writerow(['date_ist', 'live_samples', 'reported_relay_minutes'])
            for row in data['bars']:
                writer.writerow([row['date'], row['count'], row['minutes']])
            return response
        return self.page(request, 'reports', 'Reports', **data)


panel = ControlPanel(name='control')


@admin.action(description='Export selected records as CSV', permissions=['view'])
def export_csv(modeladmin, request, queryset):
    if not request.user.is_superuser:
        raise PermissionDenied
    fields = [field for field in queryset.model._meta.fields if field.name
              not in ('key_digest', 'password')]
    response = HttpResponse(content_type='text/csv', headers={
        'Content-Disposition': f'attachment; filename="{queryset.model._meta.model_name}.csv"'})
    writer = csv.writer(response)
    writer.writerow([field.name for field in fields])
    for obj in queryset.iterator():
        values = [field.value_from_object(obj) for field in fields]
        writer.writerow(["'" + v if isinstance(v, str) and v.lstrip().startswith(('=', '+', '-', '@'))
                         else v for v in values])
    return response


class DeleteControls:
    """Use Django's confirmation, cascade inspection and audit trail for every row."""
    delete_confirmation_template = 'control/delete.html'
    delete_selected_confirmation_template = 'control/delete_selected.html'

    def get_list_display(self, request):
        columns = super().get_list_display(request)
        if not self.has_delete_permission(request):
            return columns

        @admin.display(description='Actions')
        def remove_record(obj):
            if not self.has_delete_permission(request, obj):
                return 'Current account'
            url = reverse(f'control:{self.opts.app_label}_{self.opts.model_name}_delete',
                          args=[obj.pk])
            return format_html(
                '<a class="remove-record" href="{}" aria-label="Delete {}">Delete</a>',
                url, obj,
            )

        # Keep actions beside the record name on narrow screens.
        return (columns[0], remove_record, *columns[1:])


class Records(DeleteControls, admin.ModelAdmin):
    list_per_page = 25
    actions = [export_csv]

    def get_actions(self, request):
        actions = super().get_actions(request)
        if not request.user.is_superuser:
            actions.pop('export_csv', None)
        return actions


class History(Records):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


class AdminOnly:
    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    has_change_permission = has_add_permission = has_delete_permission = has_view_permission


class AccountProtection:
    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser and (obj is None or obj.pk != request.user.pk)

    def get_deleted_objects(self, objs, request):
        # Check the whole batch before Django logs or deletes any of its members.
        if any(user.pk == request.user.pk for user in objs):
            return [], {}, set(), ['Your signed-in account. Deselect it and try again.']
        return super().get_deleted_objects(objs, request)


class Accounts(AccountProtection, DeleteControls, AdminOnly, UserAdmin):
    list_display = ('username', 'first_name', 'email', 'is_active', 'is_staff', 'date_joined')
    actions = ()


class Roles(DeleteControls, AdminOnly, GroupAdmin):
    pass


class Guides(DeleteControls, SchemeAdmin):
    pass


class ClassicAccounts(AccountProtection, UserAdmin):
    pass


admin.site.unregister(User)
admin.site.register(User, ClassicAccounts)


@admin.register(Farm, site=panel)
class Fields(Records):
    form = FarmForm
    list_display = ('name', 'owner', 'location', 'area_acres', 'current_crop', 'water_limit')
    search_fields = ('name', 'owner__username', 'location', 'current_crop')
    list_filter = ('soil_type', 'irrigation_type')


@admin.register(Device, site=panel)
class Devices(Records):
    list_display = ('device_name', 'farm', 'device_type', 'gps_mode', 'last_seen')
    search_fields = ('device_name', 'device_id', 'farm__name')
    list_filter = ('demo', 'rover', 'gps_mode')
    fields = ('device_name', 'farm', 'device_id', 'device_type', 'last_seen', 'gps_mode')
    readonly_fields = fields[1:]

    def has_add_permission(self, request):
        return False


@admin.register(IoTAlert, site=panel)
class Alerts(Records):
    list_display = ('topic', 'field', 'device', 'severity', 'created_at', 'resolved')
    list_filter = ('resolved', 'device__demo', 'severity', 'topic')
    search_fields = ('message', 'field__name', 'device__device_name')
    readonly_fields = ('device', 'field', 'topic', 'severity', 'message', 'created_at')

    def has_add_permission(self, request):
        return False


def register(model, columns, search, filters, base=Records):
    panel.register(model, base, list_display=tuple(columns.split()),
                   search_fields=tuple(search.split()), list_filter=tuple(filters.split()))


panel.register(User, Accounts)
panel.register(Group, Roles)
panel.register(Scheme, Guides)
register(FarmerProfile, 'user state district phone category', 'user__username district phone', 'state category')
register(Expense, 'farmer category amount date note', 'farmer__username note', 'category date')
register(Recommendation, 'crop farmer source confidence created_at', 'crop farmer__username', 'source season', History)
register(IoTReading, 'device field crop soil_moisture water_level pump_on timestamp simulated',
         'device__device_name field__name sample_id crop', 'simulated device__rover pump_on timestamp', History)
register(ContactMessage, 'subject name email created_at', 'subject name email message', 'created_at', History)
register(Bulletin, 'title state expires published', 'title message state', 'published expires')
register(MarketPrice, 'crop market state rupees_per_quintal date published', 'market crop state', 'published state date')
register(LogEntry, 'action_time user object_repr action_flag', 'user__username object_repr', 'action_flag action_time', History)

MENU = [
    (User, 'Accounts', 'people'), (FarmerProfile, 'Farmer profiles', 'people'),
    (Farm, 'Farms', 'farm'), (Device, 'Devices', 'radio'), (IoTReading, 'Sensor history', 'soil'),
    (IoTAlert, 'Alerts', 'bell'), (Recommendation, 'Predictions', 'leaf'),
    (Expense, 'Expenses', 'wallet'), (Scheme, 'Schemes', 'gov'),
    (MarketPrice, 'Market prices', 'chart'), (Bulletin, 'Notices', 'bell'),
    (ContactMessage, 'Contact inbox', 'chat'), (Group, 'Roles & permissions', 'people'),
    (LogEntry, 'Activity log', 'book'),
]

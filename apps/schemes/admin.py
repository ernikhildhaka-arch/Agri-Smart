from django.contrib import admin

from .models import Scheme


@admin.register(Scheme)
class SchemeAdmin(admin.ModelAdmin):
    list_display = ('name', 'state', 'category', 'verified_at', 'closes_on', 'published')
    search_fields = ('name', 'state', 'reference', 'benefits')
    list_filter = ('published', 'state', 'category')
    ordering = ('state', 'name')

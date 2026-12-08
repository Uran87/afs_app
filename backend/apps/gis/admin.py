from django.contrib import admin
from django.contrib.gis.admin import GISModelAdmin

from .models import MapFeature, SensitiveObject


@admin.register(MapFeature)
class MapFeatureAdmin(GISModelAdmin):
    list_display = ("name", "layer", "kind", "created_at")
    list_filter = ("layer", "kind")
    search_fields = ("name",)


@admin.register(SensitiveObject)
class SensitiveObjectAdmin(GISModelAdmin):
    list_display = ("name", "secrecy_level", "min_zoom", "active")
    list_filter = ("secrecy_level", "active")
    search_fields = ("name", "category")

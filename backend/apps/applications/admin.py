from django.contrib import admin

from .models import Application, NumberSequence, StatusHistory


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = (
        "registry_number",
        "applicant",
        "organization",
        "status",
        "area_ha",
        "created_at",
    )
    list_filter = ("status", "organization")
    search_fields = ("registry_number", "purpose", "applicant__username")
    readonly_fields = ("created_at", "updated_at", "submitted_at", "approved_at")


@admin.register(StatusHistory)
class StatusHistoryAdmin(admin.ModelAdmin):
    list_display = ("application", "status", "changed_by", "created_at")
    list_filter = ("status",)


@admin.register(NumberSequence)
class NumberSequenceAdmin(admin.ModelAdmin):
    list_display = ("key", "value")

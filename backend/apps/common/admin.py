from django.contrib import admin

from .models import AuditEvent


@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ("created_at", "action", "user", "entity_type", "entity_id", "ip_address")
    list_filter = ("action", "entity_type")
    search_fields = ("action", "entity_id", "user__username")
    readonly_fields = (
        "user",
        "action",
        "entity_type",
        "entity_id",
        "details",
        "ip_address",
        "created_at",
    )

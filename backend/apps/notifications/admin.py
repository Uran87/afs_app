from django.contrib import admin

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = (
        "created_at",
        "recipient",
        "event",
        "title",
        "is_read",
        "email_sent_at",
        "email_error",
    )
    list_filter = ("event", "is_read")
    search_fields = ("title", "message", "recipient__username")
    raw_id_fields = ("recipient", "actor", "application")

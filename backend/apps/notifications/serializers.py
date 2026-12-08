from rest_framework import serializers

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    event_display = serializers.CharField(source="get_event_display", read_only=True)
    actor_name = serializers.CharField(
        source="actor.display_name",
        read_only=True,
        allow_null=True,
    )
    application_registry_number = serializers.CharField(
        source="application.registry_number",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = Notification
        fields = [
            "id",
            "event",
            "event_display",
            "title",
            "message",
            "application",
            "application_registry_number",
            "actor_name",
            "is_read",
            "created_at",
        ]
        read_only_fields = fields

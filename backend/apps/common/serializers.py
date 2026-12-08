from rest_framework import serializers

from .models import AuditEvent


class AuditEventSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(
        source="user.display_name",
        read_only=True,
        allow_null=True,
    )
    user_username = serializers.CharField(
        source="user.username",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = AuditEvent
        fields = [
            "id",
            "created_at",
            "user",
            "user_name",
            "user_username",
            "action",
            "entity_type",
            "entity_id",
            "details",
            "ip_address",
        ]
        read_only_fields = fields

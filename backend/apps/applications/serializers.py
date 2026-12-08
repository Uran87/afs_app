import math

from django.utils import timezone
from rest_framework import serializers

from apps.documents.serializers import DocumentSerializer

from .models import Application, StatusHistory
from .services import conflict_error_message, find_approved_conflicts

SLA_ACTIVE_STATUSES = {
    Application.Status.IN_REVIEW,
    Application.Status.MATERIALS_REVIEW,
}


class StatusHistorySerializer(serializers.ModelSerializer):
    changed_by_name = serializers.CharField(
        source="changed_by.display_name",
        read_only=True,
        allow_null=True,
    )
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = StatusHistory
        fields = [
            "id",
            "status",
            "status_display",
            "comment",
            "changed_by",
            "changed_by_name",
            "created_at",
        ]


class ApplicationListSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    applicant_name = serializers.CharField(source="applicant.display_name", read_only=True)
    organization_name = serializers.CharField(source="organization.name", read_only=True)
    operator_mode_display = serializers.CharField(
        source="get_operator_mode_display",
        read_only=True,
    )
    operator_name = serializers.SerializerMethodField()
    operator_phone = serializers.SerializerMethodField()
    is_overdue = serializers.SerializerMethodField()
    sla_days_left = serializers.SerializerMethodField()

    def get_operator_name(self, obj: Application) -> str:
        return obj.effective_operator_name

    def get_operator_phone(self, obj: Application) -> str:
        return obj.effective_operator_phone

    def _sla_active(self, obj: Application) -> bool:
        return bool(
            obj.sla_deadline
            and obj.status in SLA_ACTIVE_STATUSES
        )

    def get_is_overdue(self, obj: Application) -> bool:
        return bool(
            self._sla_active(obj) and obj.sla_deadline < timezone.now()
        )

    def get_sla_days_left(self, obj: Application) -> int | None:
        if not self._sla_active(obj):
            return None
        seconds = (obj.sla_deadline - timezone.now()).total_seconds()
        return math.ceil(seconds / 86400)

    class Meta:
        model = Application
        fields = [
            "id",
            "registry_number",
            "status",
            "status_display",
            "applicant",
            "applicant_name",
            "organization_name",
            "purpose",
            "valid_from",
            "valid_to",
            "area_ha",
            "area_geojson",
            "operator_mode",
            "operator_mode_display",
            "operator",
            "operator_name",
            "operator_phone",
            "created_at",
            "submitted_at",
            "sla_deadline",
            "is_overdue",
            "sla_days_left",
        ]
        read_only_fields = fields


class ApplicationDetailSerializer(ApplicationListSerializer):
    history = StatusHistorySerializer(many=True, read_only=True)
    documents = DocumentSerializer(many=True, read_only=True)

    class Meta(ApplicationListSerializer.Meta):
        fields = ApplicationListSerializer.Meta.fields + [
            "aircraft_type",
            "aircraft_reg_number",
            "contact_email",
            "contact_phone",
            "approved_at",
            "updated_at",
            "history",
            "documents",
        ]
        read_only_fields = fields


class ApplicationCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Application
        fields = [
            "purpose",
            "aircraft_type",
            "aircraft_reg_number",
            "valid_from",
            "valid_to",
            "area_geojson",
            "area_ha",
            "operator_mode",
            "operator",
        ]

    def validate(self, attrs):
        instance = self.instance
        valid_from = attrs.get("valid_from", getattr(instance, "valid_from", None))
        valid_to = attrs.get("valid_to", getattr(instance, "valid_to", None))
        if valid_from and valid_to and valid_from > valid_to:
            raise serializers.ValidationError(
                {"valid_to": "Дата окончания не может быть раньше даты начала."}
            )

        if "area_geojson" in attrs or not self.partial:
            geometry = attrs.get("area_geojson") or {}
            if geometry.get("type") not in {"Polygon", "MultiPolygon"}:
                raise serializers.ValidationError(
                    {"area_geojson": "Нужен полигон в формате GeoJSON."}
                )
        if "area_ha" in attrs or not self.partial:
            area_ha = attrs.get("area_ha", getattr(instance, "area_ha", 0))
            if area_ha <= 0:
                raise serializers.ValidationError(
                    {"area_ha": "Площадь должна быть больше нуля."}
                )

        area_geojson = attrs.get(
            "area_geojson",
            getattr(instance, "area_geojson", None),
        )
        if valid_from and valid_to and area_geojson:
            conflicts = find_approved_conflicts(
                valid_from=valid_from,
                valid_to=valid_to,
                area_geojson=area_geojson,
                exclude_id=instance.pk if instance else None,
            )
            if conflicts:
                raise serializers.ValidationError(
                    {"area_geojson": conflict_error_message(conflicts)}
                )

        request = self.context.get("request")
        user = request.user if request else None
        operator_mode = attrs.get(
            "operator_mode",
            getattr(instance, "operator_mode", Application.OperatorMode.SELF),
        )
        operator = attrs.get("operator", getattr(instance, "operator", None))

        if operator_mode == Application.OperatorMode.EMPLOYEE:
            if not operator:
                raise serializers.ValidationError(
                    {"operator": "Выберите оператора БЛА из списка."}
                )
            if user and operator.organization_id != user.organization_id:
                raise serializers.ValidationError(
                    {"operator": "Оператор должен быть сотрудником вашей организации."}
                )
        else:
            if user and not user.is_operator:
                raise serializers.ValidationError(
                    {
                        "operator_mode": (
                            "Вы не отмечены как оператор БЛА. Выберите другого "
                            "сотрудника организации."
                        )
                    }
                )
            attrs["operator"] = None
        return attrs


class ApplicationReviewSerializer(serializers.Serializer):
    action = serializers.ChoiceField(
        choices=[
            ("confirm", "Подтвердить"),
            ("return", "Отправить на доработку"),
        ]
    )
    comment = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=4000,
    )

    def validate(self, attrs):
        if attrs["action"] == "return" and not attrs.get("comment", "").strip():
            raise serializers.ValidationError(
                {"comment": "Укажите причину отправки на доработку."}
            )
        return attrs

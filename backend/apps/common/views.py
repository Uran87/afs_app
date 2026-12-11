from django.utils.dateparse import parse_date
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole

from .models import AuditEvent
from .serializers import AuditEventSerializer


class HealthView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        return Response({"status": "ok"})


class AdminAuditListView(APIView):
    permission_classes = [IsAdminRole]
    serializer_class = AuditEventSerializer

    @extend_schema(responses={200: AuditEventSerializer(many=True)})
    def get(self, request):
        queryset = AuditEvent.objects.select_related("user").order_by(
            "-created_at"
        )
        user_id = request.query_params.get("user")
        if user_id:
            queryset = queryset.filter(user_id=user_id)
        action = request.query_params.get("action", "").strip()
        if action:
            queryset = queryset.filter(action__icontains=action)
        entity_type = request.query_params.get("entity_type", "").strip()
        if entity_type:
            queryset = queryset.filter(entity_type=entity_type)
        entity_id = request.query_params.get("entity_id", "").strip()
        if entity_id:
            queryset = queryset.filter(entity_id=entity_id)
        date_from = parse_date(request.query_params.get("date_from", ""))
        if date_from:
            queryset = queryset.filter(created_at__date__gte=date_from)
        date_to = parse_date(request.query_params.get("date_to", ""))
        if date_to:
            queryset = queryset.filter(created_at__date__lte=date_to)

        queryset = queryset[:500]
        return Response(AuditEventSerializer(queryset, many=True).data)

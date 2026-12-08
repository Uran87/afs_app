from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Notification
from .serializers import NotificationSerializer
from .services import STAFF_ROLES, ensure_sla_notifications


class NotificationListView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        if request.user.role in STAFF_ROLES or request.user.is_superuser:
            ensure_sla_notifications()
        queryset = Notification.objects.filter(
            recipient=request.user,
        ).select_related("application", "actor")[:200]
        items = NotificationSerializer(queryset, many=True).data
        unread_count = Notification.objects.filter(
            recipient=request.user,
            is_read=False,
        ).count()
        return Response({"items": items, "unread_count": unread_count})


class NotificationReadView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: NotificationSerializer})
    def post(self, request, pk: int):
        from django.shortcuts import get_object_or_404

        notification = get_object_or_404(
            Notification,
            pk=pk,
            recipient=request.user,
        )
        if not notification.is_read:
            notification.is_read = True
            notification.save(update_fields=["is_read"])
        return Response(NotificationSerializer(notification).data)


class NotificationReadAllView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={200: OpenApiTypes.OBJECT})
    def post(self, request):
        updated = Notification.objects.filter(
            recipient=request.user,
            is_read=False,
        ).update(is_read=True)
        return Response(
            {"detail": "Все уведомления прочитаны.", "updated": updated},
            status=status.HTTP_200_OK,
        )

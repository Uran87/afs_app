import json

from django.contrib.gis.geos import GEOSGeometry
from django.db.models import Case, IntegerField, When
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.audit import log_event
from apps.documents.serializers import DocumentSerializer
from apps.documents.services import approve_permission
from apps.notifications.models import Notification
from apps.notifications.services import notify_applicant, notify_staff

from .models import Application
from .selectors import visible_applications
from .serializers import (
    SLA_ACTIVE_STATUSES,
    ApplicationCreateSerializer,
    ApplicationDetailSerializer,
    ApplicationListSerializer,
    ApplicationReviewSerializer,
)
from .services import (
    add_history,
    conflict_error_message,
    find_approved_conflicts,
    next_number,
)


ORDERING_MAP = {
    "date": ("created_at", "id"),
    "-date": ("-created_at", "-id"),
    "name": ("organization__name", "applicant__full_name", "id"),
    "-name": ("-organization__name", "-applicant__full_name", "-id"),
    "period": ("valid_from", "id"),
    "-period": ("-valid_from", "-id"),
}


class ApplicationListCreateView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ApplicationListSerializer

    @extend_schema(responses={200: ApplicationListSerializer(many=True)})
    def get(self, request):
        queryset = visible_applications(request.user)
        status_filter = request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        if request.query_params.get("overdue") in {"1", "true", "yes"}:
            queryset = queryset.filter(
                sla_deadline__lt=timezone.now(),
                status__in=SLA_ACTIVE_STATUSES,
            )
        ordering = request.query_params.get("ordering", "-date")
        if ordering in {"status", "-status"}:
            priority = Case(
                *[
                    When(status=value, then=index)
                    for index, value in enumerate(Application.Status.values)
                ],
                output_field=IntegerField(),
            )
            queryset = queryset.annotate(status_order=priority).order_by(
                "status_order" if ordering == "status" else "-status_order",
                "-created_at",
                "-id",
            )
        else:
            queryset = queryset.order_by(
                *ORDERING_MAP.get(ordering, ORDERING_MAP["-date"])
            )
        serializer = ApplicationListSerializer(queryset, many=True)
        return Response(serializer.data)

    @extend_schema(request=ApplicationCreateSerializer, responses={201: ApplicationDetailSerializer})
    def post(self, request):
        if request.user.role != "applicant":
            return Response(
                {"detail": "Создавать заявки может только заявитель."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = ApplicationCreateSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        if not request.user.organization_id:
            return Response(
                {"detail": "У пользователя не указана организация."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not request.user.email or not request.user.phone:
            return Response(
                {
                    "detail": (
                        "Укажите актуальные e-mail и номер телефона "
                        "в личном кабинете."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        application = serializer.save(
            applicant=request.user,
            organization=request.user.organization,
            contact_email=request.user.email,
            contact_phone=request.user.phone,
            status=Application.Status.DRAFT,
        )
        if application.operator_mode == Application.OperatorMode.SELF:
            application.operator_name = request.user.display_name
            application.operator_phone = request.user.phone
        else:
            application.operator_name = application.operator.full_name
            application.operator_phone = application.operator.phone
        application.save(update_fields=["operator_name", "operator_phone"])
        add_history(
            application,
            Application.Status.DRAFT,
            user=request.user,
            comment="Черновик создан.",
        )
        log_event(
            request,
            "application.created",
            entity_type="application",
            entity_id=application.pk,
        )
        return Response(
            ApplicationDetailSerializer(application, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class ApplicationAreaSearchView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ApplicationListSerializer

    @extend_schema(
        request=OpenApiTypes.OBJECT,
        responses={200: ApplicationListSerializer(many=True)},
    )
    def post(self, request):
        geometry = request.data.get("area_geojson")
        if not isinstance(geometry, dict) or geometry.get("type") not in {
            "Polygon",
            "MultiPolygon",
        }:
            return Response(
                {"detail": "Нужен полигон в формате GeoJSON."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            polygon = GEOSGeometry(json.dumps(geometry), srid=4326)
        except Exception:
            return Response(
                {"detail": "Некорректная геометрия участка."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        queryset = (
            visible_applications(request.user)
            .filter(area_geom__intersects=polygon)
            .order_by("-created_at")[:500]
        )
        return Response(ApplicationListSerializer(queryset, many=True).data)


class ApplicationDetailView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ApplicationDetailSerializer

    @extend_schema(responses={200: ApplicationDetailSerializer})
    def get(self, request, pk: int):
        application = get_object_or_404(visible_applications(request.user), pk=pk)
        serializer = ApplicationDetailSerializer(
            application,
            context={"request": request},
        )
        return Response(serializer.data)

    @extend_schema(
        request=ApplicationCreateSerializer,
        responses={200: ApplicationDetailSerializer},
    )
    def patch(self, request, pk: int):
        application = get_object_or_404(
            visible_applications(request.user),
            pk=pk,
        )
        if (
            request.user.role != "applicant"
            or application.applicant_id != request.user.pk
        ):
            return Response(
                {"detail": "Редактировать заявку может только её автор."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if application.status not in {
            Application.Status.DRAFT,
            Application.Status.REVISION_REQUESTED,
        }:
            return Response(
                {
                    "detail": (
                        "Редактировать можно только черновик или заявку "
                        "на доработке."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not request.user.email or not request.user.phone:
            return Response(
                {
                    "detail": (
                        "Укажите актуальные e-mail и номер телефона "
                        "в личном кабинете."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = ApplicationCreateSerializer(
            application,
            data=request.data,
            partial=True,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        application = serializer.save(
            contact_email=request.user.email,
            contact_phone=request.user.phone,
        )
        if application.operator_mode == Application.OperatorMode.SELF:
            application.operator_name = request.user.display_name
            application.operator_phone = request.user.phone
        else:
            application.operator_name = application.operator.full_name
            application.operator_phone = application.operator.phone
        application.save(
            update_fields=[
                "contact_email",
                "contact_phone",
                "operator_name",
                "operator_phone",
                "updated_at",
            ]
        )
        add_history(
            application,
            application.status,
            user=request.user,
            comment="Заявка изменена заявителем.",
        )
        log_event(
            request,
            "application.updated",
            entity_type="application",
            entity_id=application.pk,
        )
        return Response(
            ApplicationDetailSerializer(
                application,
                context={"request": request},
            ).data
        )


class ReviewApplicationView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ApplicationReviewSerializer

    @extend_schema(
        request=ApplicationReviewSerializer,
        responses={200: ApplicationDetailSerializer},
    )
    def post(self, request, pk: int):
        if request.user.role not in {
            "officer",
            "chief",
            "admin",
        } and not request.user.is_superuser:
            return Response(
                {"detail": "Рассматривать заявку может должностное лицо."},
                status=status.HTTP_403_FORBIDDEN,
            )

        application = get_object_or_404(
            visible_applications(request.user),
            pk=pk,
        )
        serializer = ApplicationReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        action = serializer.validated_data["action"]
        comment = serializer.validated_data.get("comment", "").strip()

        is_chief = (
            request.user.role in {"chief", "admin"}
            or request.user.is_superuser
        )
        chief_returns_from_approval = (
            application.status == Application.Status.PERMISSION_APPROVAL
            and action == "return"
            and is_chief
        )
        if application.status == Application.Status.IN_REVIEW:
            if action == "return":
                application.status = Application.Status.REVISION_REQUESTED
            else:
                application.status = Application.Status.PERMISSION_APPROVAL
                comment = (
                    comment
                    or "Заявка подтверждена и передана на утверждение."
                )
        elif chief_returns_from_approval:
            application.status = Application.Status.REVISION_REQUESTED
        else:
            return Response(
                {
                    "detail": (
                        "Действие недоступно для текущего статуса заявки."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        application.save(update_fields=["status", "updated_at"])
        add_history(
            application,
            application.status,
            user=request.user,
            comment=comment,
        )
        log_event(
            request,
            f"application.review.{action}",
            entity_type="application",
            entity_id=application.pk,
            details={"comment": comment},
        )
        event_titles = {
            "return": (
                Notification.Event.APPLICATION_RETURNED,
                "Заявка отправлена на доработку",
                comment,
            ),
            "confirm": (
                Notification.Event.APPLICATION_REVIEW_STARTED,
                "Заявка на утверждении",
                "Заявка подтверждена офицерами и передана на утверждение.",
            ),
        }
        event, title, message = event_titles[action]
        notify_applicant(
            application,
            event,
            title,
            message,
            actor=request.user,
        )
        if chief_returns_from_approval:
            notify_staff(
                application,
                event,
                title,
                message,
                actor=request.user,
                roles={"officer"},
            )
        return Response(
            ApplicationDetailSerializer(
                application,
                context={"request": request},
            ).data
        )


class SubmitApplicationView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={200: ApplicationDetailSerializer})
    def post(self, request, pk: int):
        application = get_object_or_404(
            visible_applications(request.user),
            pk=pk,
        )
        if application.applicant_id != request.user.pk:
            return Response({"detail": "Нет доступа."}, status=status.HTTP_403_FORBIDDEN)
        if application.status not in {
            Application.Status.DRAFT,
            Application.Status.REVISION_REQUESTED,
        }:
            return Response(
                {"detail": "Заявку нельзя отправить в текущем статусе."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        conflicts = find_approved_conflicts(
            valid_from=application.valid_from,
            valid_to=application.valid_to,
            area_geojson=application.area_geojson,
            exclude_id=application.pk,
        )
        if conflicts:
            return Response(
                {"detail": conflict_error_message(conflicts)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not application.registry_number:
            application.registry_number = next_number("application", "ЗАЯВ")
        application.mark_submitted()
        application.save(update_fields=["registry_number", "updated_at"])
        add_history(
            application,
            Application.Status.IN_REVIEW,
            user=request.user,
            comment="Заявка отправлена и принята на рассмотрение.",
        )
        log_event(
            request,
            "application.submitted",
            entity_type="application",
            entity_id=application.pk,
        )
        notify_staff(
            application,
            Notification.Event.APPLICATION_SUBMITTED,
            "Новая заявка",
            (
                f"{application.registry_number}: "
                f"{application.organization.name} · {application.purpose}"
            ),
            actor=request.user,
        )
        return Response(
            ApplicationDetailSerializer(application, context={"request": request}).data
        )


class ApproveApplicationView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={201: DocumentSerializer})
    def post(self, request, pk: int):
        if request.user.role not in {"chief", "admin"} and not request.user.is_superuser:
            return Response(
                {"detail": "Утверждать разрешение может только начальник Конторы."},
                status=status.HTTP_403_FORBIDDEN,
            )
        application = get_object_or_404(
            Application.objects.select_related("applicant", "organization"),
            pk=pk,
        )
        if application.status != Application.Status.PERMISSION_APPROVAL:
            return Response(
                {
                    "detail": (
                        "Утвердить разрешение можно только для заявки "
                        "со статусом «Заявка на утверждении»."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            document = approve_permission(
                application,
                request.user,
                comment=request.data.get("comment", ""),
                ip_address=request.META.get("REMOTE_ADDR"),
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        log_event(
            request,
            "document.permission.approved",
            entity_type="document",
            entity_id=document.pk,
            details={"application": application.pk},
        )
        notify_applicant(
            application,
            Notification.Event.PERMISSION_ISSUED,
            "Разрешение выдано",
            f"Разрешение {document.number} сформировано и доступно для скачивания.",
            actor=request.user,
        )
        return Response(
            DocumentSerializer(document, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

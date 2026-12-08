from __future__ import annotations

import csv
from datetime import timedelta

from django.db.models import Count, Sum
from django.db.models.functions import TruncMonth
from django.http import HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_date
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.applications.models import Application
from apps.applications.selectors import visible_applications
from apps.common.audit import log_event
from apps.materials.models import MaterialFile

ACTIVE_STATUSES = {
    status
    for status in Application.Status.values
    if status
    not in {
        Application.Status.COMPLETED,
        Application.Status.ARCHIVED,
        Application.Status.REJECTED,
        Application.Status.CANCELLED,
        Application.Status.WITHDRAWN,
        Application.Status.EXPIRED,
    }
}


def _can_view(user) -> bool:
    return bool(user.is_authenticated and user.role != "applicant")


def _filtered_applications(request):
    queryset = visible_applications(request.user)
    status_filter = request.query_params.get("status")
    if status_filter:
        queryset = queryset.filter(status=status_filter)
    organization = request.query_params.get("organization")
    if organization:
        queryset = queryset.filter(organization_id=organization)
    overdue = request.query_params.get("overdue")
    now = timezone.now()
    if overdue in {"1", "true", "yes"}:
        queryset = queryset.filter(
            sla_deadline__lt=now,
            status__in=ACTIVE_STATUSES,
        )
    date_from = parse_date(request.query_params.get("date_from", ""))
    if date_from:
        queryset = queryset.filter(created_at__date__gte=date_from)
    date_to = parse_date(request.query_params.get("date_to", ""))
    if date_to:
        queryset = queryset.filter(created_at__date__lte=date_to)
    return queryset


class ReportSummaryView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        if not _can_view(request.user):
            return Response(
                {"detail": "Отчёты доступны только персоналу."},
                status=status.HTTP_403_FORBIDDEN,
            )
        queryset = _filtered_applications(request)
        now = timezone.now()
        status_labels = dict(Application.Status.choices)

        by_status = [
            {
                "status": row["status"],
                "status_display": status_labels.get(row["status"], row["status"]),
                "count": row["count"],
            }
            for row in queryset.values("status")
            .annotate(count=Count("id"))
            .order_by("-count")
        ]
        by_organization = [
            {"organization": row["organization__name"], "count": row["count"]}
            for row in queryset.values("organization__name")
            .annotate(count=Count("id"))
            .order_by("-count")[:10]
        ]
        by_month = [
            {
                "month": row["month"].strftime("%Y-%m"),
                "count": row["count"],
            }
            for row in queryset.filter(
                created_at__gte=now - timedelta(days=365)
            )
            .annotate(month=TruncMonth("created_at"))
            .values("month")
            .annotate(count=Count("id"))
            .order_by("month")
        ]

        material_stats = MaterialFile.objects.filter(
            batch__application__in=queryset
        ).aggregate(
            total_bytes=Sum("size_bytes"),
            file_count=Count("id"),
        )

        return Response(
            {
                "total": queryset.count(),
                "active": queryset.filter(status__in=ACTIVE_STATUSES).count(),
                "completed": queryset.filter(
                    status=Application.Status.COMPLETED
                ).count(),
                "overdue": queryset.filter(
                    sla_deadline__lt=now,
                    status__in=ACTIVE_STATUSES,
                ).count(),
                "due_soon": queryset.filter(
                    sla_deadline__gte=now,
                    sla_deadline__lte=now + timedelta(days=2),
                    status__in=ACTIVE_STATUSES,
                ).count(),
                "materials_total_bytes": material_stats["total_bytes"] or 0,
                "materials_file_count": material_stats["file_count"] or 0,
                "by_status": by_status,
                "by_organization": by_organization,
                "by_month": by_month,
            }
        )


class ApplicationExportView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={(200, "text/csv"): OpenApiTypes.BINARY})
    def get(self, request):
        if not _can_view(request.user):
            return Response(
                {"detail": "Экспорт доступен только персоналу."},
                status=status.HTTP_403_FORBIDDEN,
            )
        queryset = _filtered_applications(request).select_related(
            "applicant",
            "organization",
            "operator",
        )
        material_rows = MaterialFile.objects.filter(
            batch__application__in=queryset
        ).values("batch__application_id").annotate(
            file_count=Count("id"),
            total_bytes=Sum("size_bytes"),
        )
        material_map = {
            row["batch__application_id"]: row for row in material_rows
        }

        response = HttpResponse(content_type="text/csv; charset=utf-8")
        filename = f"applications-{timezone.localdate():%Y%m%d}.csv"
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        response.write("\ufeff")
        writer = csv.writer(response, delimiter=";")
        writer.writerow(
            [
                "Номер",
                "Статус",
                "Организация",
                "Заявитель",
                "Оператор БЛА",
                "Цель",
                "Период с",
                "Период по",
                "Площадь, га",
                "Создано",
                "Срок рассмотрения",
                "Просрочено",
                "Файлов",
                "Объём, ГБ",
            ]
        )
        now = timezone.now()
        for application in queryset:
            materials = material_map.get(application.pk, {})
            total_bytes = materials.get("total_bytes") or 0
            overdue = bool(
                application.sla_deadline
                and application.sla_deadline < now
                and application.status in ACTIVE_STATUSES
            )
            writer.writerow(
                [
                    application.registry_number or f"#{application.pk}",
                    application.get_status_display(),
                    application.organization.name,
                    application.applicant.display_name,
                    application.effective_operator_name,
                    application.purpose,
                    application.valid_from.strftime("%d.%m.%Y"),
                    application.valid_to.strftime("%d.%m.%Y"),
                    application.area_ha,
                    timezone.localtime(application.created_at).strftime(
                        "%d.%m.%Y %H:%M"
                    ),
                    (
                        timezone.localtime(application.sla_deadline).strftime(
                            "%d.%m.%Y %H:%M"
                        )
                        if application.sla_deadline
                        else ""
                    ),
                    "да" if overdue else "нет",
                    materials.get("file_count") or 0,
                    f"{total_bytes / 1024**3:.2f}" if total_bytes else "0.00",
                ]
            )
        log_event(
            request,
            "report.applications.exported",
            entity_type="report",
            details={"rows": queryset.count()},
        )
        return response

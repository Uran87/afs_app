from __future__ import annotations

import json
from datetime import timedelta

from django.contrib.gis.geos import GEOSGeometry
from django.db import transaction
from django.utils import timezone

from .models import Application, NumberSequence, StatusHistory

APPROVED_CONFLICT_STATUSES = {
    Application.Status.APPROVED,
    Application.Status.MATERIALS_PENDING,
    Application.Status.MATERIALS_REVIEW,
    Application.Status.ACT_REFUSED,
    Application.Status.COMPLETED,
    Application.Status.ARCHIVED,
}


def next_number(key: str, prefix: str, width: int = 6) -> str:
    """Атомарно выдаёт следующий номер вида PREFIX-YYYY-000001."""
    year = timezone.localdate().year
    sequence_key = f"{key}:{year}"
    with transaction.atomic():
        sequence, _ = NumberSequence.objects.select_for_update().get_or_create(
            key=sequence_key,
            defaults={"value": 0},
        )
        sequence.value += 1
        sequence.save(update_fields=["value"])
    return f"{prefix}-{year}-{sequence.value:0{width}d}"


def add_history(
    application: Application,
    status: str,
    *,
    user=None,
    comment: str = "",
) -> StatusHistory:
    return StatusHistory.objects.create(
        application=application,
        status=status,
        changed_by=user,
        comment=comment,
    )


REVISION_DEADLINE_DAYS = 5


def reject_stale_revisions() -> int:
    """Автоматически отклоняет заявки, зависшие в доработке более 5 дней."""
    from apps.notifications.models import Notification
    from apps.notifications.services import notify_applicant

    cutoff = timezone.now() - timedelta(days=REVISION_DEADLINE_DAYS)
    applications = Application.objects.filter(
        status=Application.Status.REVISION_REQUESTED
    ).select_related("applicant")
    rejected = 0
    for application in applications:
        last_revision = (
            StatusHistory.objects.filter(
                application=application,
                status=Application.Status.REVISION_REQUESTED,
            )
            .order_by("-created_at")
            .first()
        )
        if not last_revision or last_revision.created_at > cutoff:
            continue
        application.status = Application.Status.REJECTED
        application.save(update_fields=["status", "updated_at"])
        add_history(
            application,
            Application.Status.REJECTED,
            comment=(
                "Заявка отклонена автоматически: истёк 5-дневный срок "
                "доработки после возврата."
            ),
        )
        notify_applicant(
            application,
            Notification.Event.APPLICATION_REJECTED,
            "Заявка отклонена",
            (
                "Истёк 5-дневный срок доработки после возврата заявки. "
                "Заявка переведена в статус «Отклонено»."
            ),
        )
        rejected += 1
    return rejected


def find_approved_conflicts(
    *,
    valid_from,
    valid_to,
    area_geojson,
    exclude_id: int | None = None,
) -> list[Application]:
    """Ищет утверждённые заявки с пересечением территории и дат полёта."""
    if not valid_from or not valid_to or not area_geojson:
        return []
    try:
        polygon = GEOSGeometry(json.dumps(area_geojson), srid=4326)
    except Exception:
        return []
    queryset = Application.objects.filter(
        status__in=APPROVED_CONFLICT_STATUSES,
        valid_from__lte=valid_to,
        valid_to__gte=valid_from,
        area_geom__intersects=polygon,
    ).select_related("organization", "applicant")
    if exclude_id:
        queryset = queryset.exclude(pk=exclude_id)
    return list(queryset.order_by("valid_from")[:20])


def conflict_error_message(conflicts: list[Application]) -> str:
    parts = []
    for application in conflicts[:5]:
        number = application.registry_number or f"#{application.pk}"
        parts.append(
            f"{number} "
            f"({application.valid_from:%d.%m.%Y}–{application.valid_to:%d.%m.%Y})"
        )
    suffix = f" и ещё {len(conflicts) - 5}" if len(conflicts) > 5 else ""
    return (
        "Область и даты полёта пересекаются с уже утверждёнными заявками: "
        + ", ".join(parts)
        + suffix
        + "."
    )

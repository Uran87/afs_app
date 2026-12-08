from __future__ import annotations

from django.http import HttpRequest

from .models import AuditEvent


def client_ip(request: HttpRequest) -> str | None:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def log_event(
    request: HttpRequest,
    action: str,
    *,
    entity_type: str = "",
    entity_id: str | int = "",
    details: dict | None = None,
) -> AuditEvent:
    return AuditEvent.objects.create(
        user=request.user if request.user.is_authenticated else None,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        details=details or {},
        ip_address=client_ip(request),
    )

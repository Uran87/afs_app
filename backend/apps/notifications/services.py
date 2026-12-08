from __future__ import annotations

import math
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from apps.accounts.models import User

from .models import Notification

STAFF_ROLES = {User.Role.OFFICER, User.Role.CHIEF, User.Role.ADMIN}
SLA_STATUSES = {
    "in_review",
    "materials_review",
}


def send_notification_email(notification: Notification) -> None:
    email = notification.recipient.email
    if not email:
        return
    application = notification.application
    base_url = settings.PUBLIC_BASE_URL.rstrip("/")
    link = (
        f"{base_url}/applications/{application.pk}"
        if application
        else base_url
    )
    registry = ""
    if application:
        registry = (
            f"\nЗаявка: "
            f"{application.registry_number or f'#{application.pk}'}"
        )
    subject = f"[Аэрофотосъёмка ГШ ВС] {notification.title}"
    body = (
        f"Здравствуйте, {notification.recipient.display_name}!\n\n"
        f"{notification.title}\n\n"
        f"{notification.message}{registry}\n\n"
        f"Открыть: {link}\n\n"
        "Аэрофотосъёмка ГШ ВС"
    )
    try:
        send_mail(
            subject,
            body,
            settings.DEFAULT_FROM_EMAIL,
            [email],
            fail_silently=False,
        )
        notification.email_sent_at = timezone.now()
        notification.email_error = ""
    except Exception as exc:  # noqa: BLE001
        notification.email_error = str(exc)[:1000]
    notification.save(update_fields=["email_sent_at", "email_error"])


def _create(
    *,
    recipient,
    application,
    event: str,
    title: str,
    message: str,
    actor=None,
) -> Notification:
    notification = Notification.objects.create(
        recipient=recipient,
        actor=actor if actor and actor.is_authenticated else None,
        application=application,
        event=event,
        title=title,
        message=message,
    )
    send_notification_email(notification)
    return notification


def notify_user(
    user,
    application,
    event: str,
    title: str,
    message: str,
    *,
    actor=None,
) -> Notification | None:
    if not user or not user.is_active:
        return None
    if actor and actor.pk == user.pk:
        return None
    return _create(
        recipient=user,
        application=application,
        event=event,
        title=title,
        message=message,
        actor=actor,
    )


def notify_staff(
    application,
    event: str,
    title: str,
    message: str,
    *,
    actor=None,
    roles=STAFF_ROLES,
) -> list[Notification]:
    users = User.objects.filter(role__in=roles, is_active=True)
    if actor:
        users = users.exclude(pk=actor.pk)
    return [
        _create(
            recipient=user,
            application=application,
            event=event,
            title=title,
            message=message,
            actor=actor,
        )
        for user in users
    ]


def notify_applicant(
    application,
    event: str,
    title: str,
    message: str,
    *,
    actor=None,
) -> Notification | None:
    return notify_user(
        application.applicant,
        application,
        event,
        title,
        message,
        actor=actor,
    )


def ensure_sla_notifications() -> int:
    """Создаёт разовые напоминания о приближении срока и просрочке."""
    from apps.applications.models import Application

    now = timezone.now()
    warning_threshold = now + timedelta(days=2)
    applications = list(
        Application.objects.filter(
            sla_deadline__isnull=False,
            status__in=SLA_STATUSES,
            sla_deadline__lte=warning_threshold,
        ).select_related("applicant", "organization")
    )
    if not applications:
        return 0

    staff = list(
        User.objects.filter(role__in=STAFF_ROLES, is_active=True)
    )
    if not staff:
        return 0

    application_ids = [application.pk for application in applications]
    existing = set(
        Notification.objects.filter(
            application_id__in=application_ids,
            recipient__in=staff,
            event__in=[Notification.Event.SLA_WARNING, Notification.Event.SLA_OVERDUE],
        ).values_list("application_id", "recipient_id", "event")
    )

    created = 0
    for application in applications:
        is_overdue = application.sla_deadline < now
        event = (
            Notification.Event.SLA_OVERDUE
            if is_overdue
            else Notification.Event.SLA_WARNING
        )
        days = max(
            1,
            math.ceil(
                abs((application.sla_deadline - now).total_seconds()) / 86400
            ),
        )
        title = (
            "Срок рассмотрения просрочен"
            if is_overdue
            else "Приближается срок рассмотрения"
        )
        message = (
            f"{application.registry_number or f'#{application.pk}'}: "
            f"{'просрочено на' if is_overdue else 'осталось'} {days} дн."
        )
        for user in staff:
            key = (application.pk, user.pk, event)
            if key in existing:
                continue
            _create(
                recipient=user,
                application=application,
                event=event,
                title=title,
                message=message,
            )
            existing.add(key)
            created += 1
    return created

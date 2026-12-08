from django.conf import settings
from django.db import models


class Notification(models.Model):
    class Event(models.TextChoices):
        APPLICATION_SUBMITTED = "application_submitted", "Заявка подана"
        APPLICATION_REVIEW_STARTED = "review_started", "Взято на рассмотрение"
        APPLICATION_RETURNED = "application_returned", "Возвращено на доработку"
        APPLICATION_REJECTED = "application_rejected", "Отклонено"
        PERMISSION_ISSUED = "permission_issued", "Разрешение выдано"
        MATERIALS_SUBMITTED = "materials_submitted", "Материалы отправлены"
        MATERIALS_RETURNED = "materials_returned", "Материалы возвращены"
        MATERIALS_ACCEPTED = "materials_accepted", "Материалы приняты"
        ACT_APPROVED = "act_approved", "Акт контрольного просмотра сформирован"
        ACT_REFUSED = "act_refused", "Отказано в выдаче акта"
        ACT_PENDING = "act_pending", "Акт ожидает утверждения"
        SLA_WARNING = "sla_warning", "Приближается срок рассмотрения"
        SLA_OVERDUE = "sla_overdue", "Срок рассмотрения просрочен"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Получатель",
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Инициатор",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sent_notifications",
    )
    application = models.ForeignKey(
        "applications.Application",
        verbose_name="Заявление",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="notifications",
    )
    event = models.CharField("Событие", max_length=40, choices=Event.choices)
    title = models.CharField("Заголовок", max_length=255)
    message = models.TextField("Текст", blank=True)
    is_read = models.BooleanField("Прочитано", default=False)
    email_sent_at = models.DateTimeField("Email отправлен", null=True, blank=True)
    email_error = models.TextField("Ошибка отправки email", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Уведомление"
        verbose_name_plural = "Уведомления"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["recipient", "is_read"]),
        ]

    def __str__(self) -> str:
        return f"{self.recipient}: {self.title}"

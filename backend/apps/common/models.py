from django.conf import settings
from django.db import models


class AuditEvent(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Пользователь",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_events",
    )
    action = models.CharField("Действие", max_length=100)
    entity_type = models.CharField("Тип объекта", max_length=100, blank=True)
    entity_id = models.CharField("ID объекта", max_length=100, blank=True)
    details = models.JSONField("Детали", default=dict, blank=True)
    ip_address = models.GenericIPAddressField("IP", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Событие аудита"
        verbose_name_plural = "События аудита"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.action}"

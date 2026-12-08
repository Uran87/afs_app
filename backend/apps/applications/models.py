import json
from datetime import timedelta

from django.conf import settings
from django.contrib.gis.db.models import MultiPolygonField
from django.contrib.gis.geos import GEOSGeometry, MultiPolygon
from django.db import models
from django.utils import timezone


class Application(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Черновик"
        IN_REVIEW = "in_review", "Заявка на рассмотрении"
        PERMISSION_APPROVAL = "permission_approval", "Заявка на утверждении"
        REVISION_REQUESTED = "revision_requested", "Отправлено на доработку"
        REJECTED = "rejected", "Отклонено"
        APPROVED = "approved", "Заявка одобрена"
        MATERIALS_PENDING = "materials_pending", "Ожидание материалов"
        MATERIALS_REVIEW = "materials_review", "АФС на контрольном просмотре"
        ACT_REFUSED = "act_refused", "Отказано в выдаче акта"
        COMPLETED = "completed", "Закрыта"
        ARCHIVED = "archived", "Архив"
        WITHDRAWN = "withdrawn", "Отозвано"
        EXPIRED = "expired", "Истекло"
        CANCELLED = "cancelled", "Отменено"

    registry_number = models.CharField(
        "Регистрационный номер",
        max_length=32,
        unique=True,
        null=True,
        blank=True,
    )
    applicant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Заявитель",
        on_delete=models.PROTECT,
        related_name="applications",
    )
    organization = models.ForeignKey(
        "accounts.Organization",
        verbose_name="Организация",
        on_delete=models.PROTECT,
        related_name="applications",
    )
    status = models.CharField(
        "Статус",
        max_length=32,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    purpose = models.TextField("Цель АФС")
    aircraft_type = models.CharField("Тип воздушного судна / БПЛА", max_length=255)
    aircraft_reg_number = models.CharField(
        "Регистрационный номер",
        max_length=100,
        blank=True,
    )
    valid_from = models.DateField("Дата начала")
    valid_to = models.DateField("Дата окончания")
    area_geojson = models.JSONField("Полигон (GeoJSON)", default=dict, blank=True)
    area_geom = MultiPolygonField(
        "Полигон (PostGIS)",
        srid=4326,
        null=True,
        blank=True,
        spatial_index=True,
    )
    area_ha = models.DecimalField(
        "Площадь, га",
        max_digits=14,
        decimal_places=2,
        default=0,
    )
    contact_email = models.EmailField("Email для связи")
    contact_phone = models.CharField("Телефон для связи", max_length=50, blank=True)

    class OperatorMode(models.TextChoices):
        SELF = "self", "Оператор — заявитель"
        EMPLOYEE = "employee", "Другой сотрудник организации"

    operator_mode = models.CharField(
        "Кто выполняет съёмку",
        max_length=20,
        choices=OperatorMode.choices,
        default=OperatorMode.SELF,
    )
    operator = models.ForeignKey(
        "accounts.Operator",
        verbose_name="Оператор БЛА",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="applications",
    )
    operator_name = models.CharField("ФИО оператора", max_length=255, blank=True)
    operator_phone = models.CharField("Телефон оператора", max_length=50, blank=True)

    consent_pd = models.BooleanField("Согласие на обработку ПДн", default=False)
    submitted_at = models.DateTimeField("Отправлено", null=True, blank=True)
    approved_at = models.DateTimeField("Утверждено", null=True, blank=True)
    sla_deadline = models.DateTimeField("Срок рассмотрения", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Заявление"
        verbose_name_plural = "Заявления"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.registry_number or f"Заявка #{self.pk}"

    @property
    def is_editable(self) -> bool:
        return self.status in {self.Status.DRAFT, self.Status.REVISION_REQUESTED}

    def save(self, *args, **kwargs):
        if self.area_geojson:
            geometry = GEOSGeometry(json.dumps(self.area_geojson), srid=4326)
            if geometry.geom_type == "Polygon":
                geometry = MultiPolygon(geometry)
            if self.area_geom is None or not self.area_geom.equals(geometry):
                self.area_geom = geometry
                update_fields = kwargs.get("update_fields")
                if update_fields is not None:
                    kwargs["update_fields"] = set(update_fields) | {"area_geom"}
        return super().save(*args, **kwargs)

    @property
    def effective_operator_name(self) -> str:
        if self.operator_name:
            return self.operator_name
        if self.operator_mode == self.OperatorMode.SELF:
            return self.applicant.display_name
        return self.operator.full_name if self.operator_id else ""

    @property
    def effective_operator_phone(self) -> str:
        if self.operator_phone:
            return self.operator_phone
        if self.operator_mode == self.OperatorMode.SELF:
            return self.applicant.phone
        return self.operator.phone if self.operator_id else ""

    def mark_submitted(self) -> None:
        now = timezone.now()
        self.status = self.Status.IN_REVIEW
        self.submitted_at = now
        self.sla_deadline = now + timedelta(days=10)
        self.save(update_fields=["status", "submitted_at", "sla_deadline", "updated_at"])


class NumberSequence(models.Model):
    key = models.CharField("Ключ", max_length=100, unique=True)
    value = models.PositiveIntegerField("Значение", default=0)

    class Meta:
        verbose_name = "Счётчик номеров"
        verbose_name_plural = "Счётчики номеров"

    def __str__(self) -> str:
        return f"{self.key}={self.value}"


class StatusHistory(models.Model):
    application = models.ForeignKey(
        Application,
        verbose_name="Заявление",
        on_delete=models.CASCADE,
        related_name="history",
    )
    status = models.CharField("Статус", max_length=32, choices=Application.Status.choices)
    comment = models.TextField("Комментарий", blank=True)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Изменил",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "История статуса"
        verbose_name_plural = "История статусов"
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"{self.application} → {self.get_status_display()}"

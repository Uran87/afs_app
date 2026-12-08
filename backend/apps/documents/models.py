import uuid

from django.conf import settings
from django.db import models


class Document(models.Model):
    class Type(models.TextChoices):
        PERMISSION = "permission", "Разрешение на АФС"
        CONTROL_ACT = "control_act", "Акт контрольного просмотра АФС"

    class Status(models.TextChoices):
        DRAFT = "draft", "Черновик"
        APPROVED = "approved", "Утверждён"
        ISSUED = "issued", "Выдан"
        REVOKED = "revoked", "Отозван"

    application = models.ForeignKey(
        "applications.Application",
        verbose_name="Заявление",
        on_delete=models.CASCADE,
        related_name="documents",
    )
    doc_type = models.CharField("Тип документа", max_length=32, choices=Type.choices)
    number = models.CharField("Номер", max_length=32, unique=True)
    status = models.CharField(
        "Статус",
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    pdf_file = models.FileField("PDF", upload_to="documents/%Y/%m/", blank=True)
    qr_token = models.UUIDField("QR-токен", default=uuid.uuid4, unique=True, editable=False)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Утвердил",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_documents",
    )
    approved_at = models.DateTimeField("Утверждён", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Документ"
        verbose_name_plural = "Документы"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.get_doc_type_display()} {self.number}"

    @property
    def is_approved(self) -> bool:
        return self.status in {self.Status.APPROVED, self.Status.ISSUED}


class DocumentApproval(models.Model):
    class Decision(models.TextChoices):
        APPROVED = "approved", "Утверждено"
        REJECTED = "rejected", "Отклонено"

    document = models.ForeignKey(
        Document,
        verbose_name="Документ",
        on_delete=models.CASCADE,
        related_name="approvals",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Пользователь",
        on_delete=models.PROTECT,
        related_name="document_approvals",
    )
    role_code = models.CharField("Роль", max_length=32)
    decision = models.CharField("Решение", max_length=20, choices=Decision.choices)
    comment = models.TextField("Комментарий", blank=True)
    ip_address = models.GenericIPAddressField("IP", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Утверждение документа"
        verbose_name_plural = "Утверждения документов"
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"{self.document} — {self.get_decision_display()} ({self.user})"

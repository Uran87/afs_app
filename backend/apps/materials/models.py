from django.conf import settings
from django.db import models
from django.utils import timezone


class MaterialBatch(models.Model):
    class Status(models.TextChoices):
        UPLOADING = "uploading", "Загрузка"
        PROCESSING = "processing", "Обработка"
        READY = "ready", "Готово к отправке"
        SUBMITTED = "submitted", "Отправлено на рассмотрение"
        PARTIAL = "partial", "Частично загружено"
        FAILED = "failed", "Ошибка"

    application = models.OneToOneField(
        "applications.Application",
        verbose_name="Заявление",
        on_delete=models.CASCADE,
        related_name="material_batch",
    )
    status = models.CharField(
        "Статус",
        max_length=20,
        choices=Status.choices,
        default=Status.UPLOADING,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Создал",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="material_batches",
    )
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Отправил на рассмотрение",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="submitted_material_batches",
    )
    submitted_at = models.DateTimeField("Отправлено на рассмотрение", null=True, blank=True)

    class ReviewDecision(models.TextChoices):
        ACCEPTED = "accepted", "Заявка закрыта, акт сформирован"
        REFUSED = "refused", "Отказано в выдаче акта"
        RETURNED = "returned", "Возвращены на доработку"

    review_decision = models.CharField(
        "Решение контрольного просмотра",
        max_length=20,
        choices=ReviewDecision.choices,
        blank=True,
    )
    review_comment = models.TextField("Комментарий контрольного просмотра", blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Проверил",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_material_batches",
    )
    reviewed_at = models.DateTimeField("Проверено", null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Пакет материалов"
        verbose_name_plural = "Пакеты материалов"

    def __str__(self) -> str:
        return f"Материалы {self.application}"

    @property
    def total_bytes(self) -> int:
        return sum(file.size_bytes for file in self.files.all())

    @property
    def file_count(self) -> int:
        return self.files.count()


class MaterialFile(models.Model):
    class Status(models.TextChoices):
        UPLOADED = "uploaded", "Загружен"
        PROCESSING = "processing", "Обработка"
        READY = "ready", "Готов"
        FAILED = "failed", "Ошибка"

    batch = models.ForeignKey(
        MaterialBatch,
        verbose_name="Пакет",
        on_delete=models.CASCADE,
        related_name="files",
    )
    original_name = models.CharField("Имя файла", max_length=500)
    content_type = models.CharField("Тип", max_length=200, blank=True)
    size_bytes = models.BigIntegerField("Размер, байт", default=0)
    storage_key = models.CharField("Ключ в S3", max_length=1000, unique=True)
    etag = models.CharField("ETag", max_length=200, blank=True)
    checksum_sha256 = models.CharField("SHA-256", max_length=64, blank=True)
    status = models.CharField(
        "Статус",
        max_length=20,
        choices=Status.choices,
        default=Status.UPLOADED,
    )
    metadata = models.JSONField("Метаданные", default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Файл материала"
        verbose_name_plural = "Файлы материалов"
        ordering = ["created_at"]

    def __str__(self) -> str:
        return self.original_name


class MaterialAnnotation(models.Model):
    file = models.ForeignKey(
        MaterialFile,
        verbose_name="Файл",
        on_delete=models.CASCADE,
        related_name="annotations",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Автор",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="material_annotations",
    )
    comment = models.TextField("Замечание")
    resolved = models.BooleanField("Исправлено", default=False)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Исправил",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_material_annotations",
    )
    resolved_at = models.DateTimeField("Исправлено", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Замечание к материалу"
        verbose_name_plural = "Замечания к материалам"
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"{self.file}: {self.comment[:50]}"


class MaterialUpload(models.Model):
    class Status(models.TextChoices):
        INITIATED = "initiated", "Инициирована"
        COMPLETED = "completed", "Завершена"
        ABORTED = "aborted", "Отменена"

    batch = models.ForeignKey(
        MaterialBatch,
        verbose_name="Пакет",
        on_delete=models.CASCADE,
        related_name="uploads",
    )
    upload_id = models.CharField("S3 UploadId", max_length=512, unique=True)
    storage_key = models.CharField("Ключ в S3", max_length=1000)
    filename = models.CharField("Имя файла", max_length=500)
    content_type = models.CharField("Тип", max_length=200, blank=True)
    size_bytes = models.BigIntegerField("Размер, байт")
    part_size = models.BigIntegerField("Размер части, байт")
    part_count = models.IntegerField("Количество частей")
    status = models.CharField(
        "Статус",
        max_length=20,
        choices=Status.choices,
        default=Status.INITIATED,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Создал",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="material_uploads",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Загрузка материала"
        verbose_name_plural = "Загрузки материалов"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.filename} ({self.upload_id[:8]}…)"

    def mark_completed(self) -> None:
        self.status = self.Status.COMPLETED
        self.completed_at = timezone.now()
        self.save(update_fields=["status", "completed_at"])

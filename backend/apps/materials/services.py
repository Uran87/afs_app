from __future__ import annotations

import math
import os
import uuid
from pathlib import Path

import boto3
from botocore.config import Config
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.applications.models import Application

from .models import MaterialBatch, MaterialFile, MaterialUpload


def _client(*, public: bool = False):
    endpoint = (
        settings.S3_PUBLIC_ENDPOINT_URL
        if public
        else settings.AWS_S3_ENDPOINT_URL
    )
    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        region_name=settings.AWS_S3_REGION_NAME,
        use_ssl=settings.AWS_S3_USE_SSL,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )


def _bucket() -> str:
    return settings.AWS_STORAGE_BUCKET_NAME


def _safe_filename(filename: str) -> str:
    name = Path(filename).name.replace("\\", "_").replace("/", "_").strip()
    return name[:200] or "material.bin"


def _part_size(size_bytes: int) -> tuple[int, int]:
    min_part = settings.MATERIAL_MIN_PART_SIZE
    max_parts = settings.MATERIAL_MAX_PARTS
    raw = max(min_part, math.ceil(size_bytes / max_parts))
    # округляем вверх до 1 МБ
    mib = 1024**2
    part_size = math.ceil(raw / mib) * mib
    part_count = max(1, math.ceil(size_bytes / part_size))
    if part_count > max_parts:
        raise ValidationError("Слишком большой файл для multipart-загрузки.")
    return part_size, part_count


def ensure_batch(application: Application, user) -> MaterialBatch:
    batch, _ = MaterialBatch.objects.get_or_create(
        application=application,
        defaults={"created_by": user},
    )
    return batch


def validate_material_size(batch: MaterialBatch, size_bytes: int) -> None:
    if size_bytes <= 0:
        raise ValidationError("Размер файла должен быть больше нуля.")
    if size_bytes > settings.MATERIAL_MAX_FILE_SIZE:
        raise ValidationError("Файл превышает максимальный размер 2,5 ТБ.")
    current = batch.total_bytes
    if current + size_bytes > settings.MATERIAL_MAX_TOTAL_SIZE:
        raise ValidationError("Превышен общий лимит материалов по заявке (2,5 ТБ).")


def create_upload(
    application: Application,
    user,
    *,
    filename: str,
    content_type: str,
    size_bytes: int,
) -> MaterialUpload:
    if not getattr(settings, "USE_S3", False):
        raise ValidationError("S3-хранилище не настроено.")
    batch = ensure_batch(application, user)
    if batch.status == MaterialBatch.Status.SUBMITTED:
        batch.status = MaterialBatch.Status.UPLOADING
        batch.submitted_at = None
        batch.submitted_by = None
        batch.save(update_fields=["status", "submitted_at", "submitted_by", "updated_at"])
    validate_material_size(batch, size_bytes)
    part_size, part_count = _part_size(size_bytes)
    safe_name = _safe_filename(filename)
    key = (
        f"materials/{application.pk}/{batch.pk}/"
        f"{uuid.uuid4().hex}/{safe_name}"
    )
    client = _client()
    response = client.create_multipart_upload(
        Bucket=_bucket(),
        Key=key,
        ContentType=content_type or "application/octet-stream",
        Metadata={
            "application_id": str(application.pk),
            "uploaded_by": str(user.pk),
        },
    )
    return MaterialUpload.objects.create(
        batch=batch,
        upload_id=response["UploadId"],
        storage_key=key,
        filename=safe_name,
        content_type=content_type or "application/octet-stream",
        size_bytes=size_bytes,
        part_size=part_size,
        part_count=part_count,
        created_by=user,
    )


def presign_parts(upload: MaterialUpload, part_numbers: list[int]) -> list[dict]:
    if upload.status != MaterialUpload.Status.INITIATED:
        raise ValidationError("Загрузка уже завершена или отменена.")
    if not part_numbers:
        raise ValidationError("Нужен хотя бы один номер части.")
    if len(part_numbers) > 200:
        raise ValidationError("За один раз можно запросить не более 200 частей.")
    client = _client(public=True)
    result = []
    for number in part_numbers:
        number = int(number)
        if number < 1 or number > upload.part_count:
            raise ValidationError(f"Неверный номер части: {number}.")
        url = client.generate_presigned_url(
            "upload_part",
            Params={
                "Bucket": _bucket(),
                "Key": upload.storage_key,
                "UploadId": upload.upload_id,
                "PartNumber": number,
            },
            ExpiresIn=3600,
        )
        result.append({"part_number": number, "url": url})
    return result


def complete_upload(
    upload: MaterialUpload,
    parts: list[dict],
    *,
    checksum_sha256: str = "",
) -> MaterialFile:
    if upload.status != MaterialUpload.Status.INITIATED:
        raise ValidationError("Загрузка уже завершена или отменена.")
    if not parts:
        raise ValidationError("Нужен список загруженных частей.")
    normalized = []
    for part in parts:
        try:
            number = int(part["part_number"])
            etag = str(part["etag"]).strip().strip('"')
        except (KeyError, TypeError, ValueError):
            raise ValidationError("Неверный формат части загрузки.")
        if number < 1 or number > upload.part_count:
            raise ValidationError(f"Неверный номер части: {number}.")
        normalized.append({"PartNumber": number, "ETag": f'"{etag}"'})
    normalized.sort(key=lambda item: item["PartNumber"])

    client = _client()
    client.complete_multipart_upload(
        Bucket=_bucket(),
        Key=upload.storage_key,
        UploadId=upload.upload_id,
        MultipartUpload={"Parts": normalized},
    )
    head = client.head_object(Bucket=_bucket(), Key=upload.storage_key)
    with transaction.atomic():
        material = MaterialFile.objects.create(
            batch=upload.batch,
            original_name=upload.filename,
            content_type=upload.content_type,
            size_bytes=int(head.get("ContentLength", upload.size_bytes)),
            storage_key=upload.storage_key,
            etag=str(head.get("ETag", "")).strip('"'),
            checksum_sha256=checksum_sha256,
            status=MaterialFile.Status.PROCESSING,
            metadata={},
        )
        upload.mark_completed()
        batch = upload.batch
        batch.status = MaterialBatch.Status.PROCESSING
        batch.save(update_fields=["status", "updated_at"])

    from .tasks import process_material_file

    process_material_file.delay(material.pk)
    return material


def abort_upload(upload: MaterialUpload) -> None:
    if upload.status != MaterialUpload.Status.INITIATED:
        return
    client = _client()
    client.abort_multipart_upload(
        Bucket=_bucket(),
        Key=upload.storage_key,
        UploadId=upload.upload_id,
    )
    upload.status = MaterialUpload.Status.ABORTED
    upload.save(update_fields=["status"])


def presign_download(material: MaterialFile) -> str:
    client = _client(public=True)
    return client.generate_presigned_url(
        "get_object",
        Params={"Bucket": _bucket(), "Key": material.storage_key},
        ExpiresIn=3600,
    )


def refresh_batch_status(batch: MaterialBatch) -> None:
    if batch.status == MaterialBatch.Status.SUBMITTED:
        return
    files = list(batch.files.all())
    if not files:
        batch.status = MaterialBatch.Status.UPLOADING
    elif any(file.status == MaterialFile.Status.FAILED for file in files):
        batch.status = MaterialBatch.Status.FAILED
    elif all(file.status == MaterialFile.Status.READY for file in files):
        batch.status = MaterialBatch.Status.READY
    else:
        batch.status = MaterialBatch.Status.PROCESSING
    batch.save(update_fields=["status", "updated_at"])


def submit_materials(application: Application, user):
    """Переводит заявку в статус рассмотрения материалов."""
    from apps.applications.services import add_history

    batch = getattr(application, "material_batch", None)
    if batch is None or batch.files.count() == 0:
        raise ValidationError("Сначала загрузите хотя бы один файл материалов.")
    if batch.uploads.filter(status=MaterialUpload.Status.INITIATED).exists():
        raise ValidationError("Дождитесь завершения текущей загрузки файлов.")
    if batch.files.exclude(status=MaterialFile.Status.READY).exists():
        raise ValidationError("Дождитесь обработки всех загруженных файлов.")
    if application.status not in {
        Application.Status.APPROVED,
        Application.Status.MATERIALS_PENDING,
        Application.Status.ACT_REFUSED,
    }:
        raise ValidationError("Материалы уже отправлены или заявка в другом статусе.")

    with transaction.atomic():
        batch.status = MaterialBatch.Status.SUBMITTED
        batch.submitted_by = user
        batch.submitted_at = timezone.now()
        batch.review_decision = ""
        batch.review_comment = ""
        batch.reviewed_by = None
        batch.reviewed_at = None
        batch.save(
            update_fields=[
                "status",
                "submitted_by",
                "submitted_at",
                "review_decision",
                "review_comment",
                "reviewed_by",
                "reviewed_at",
                "updated_at",
            ]
        )
        application.status = Application.Status.MATERIALS_REVIEW
        application.save(update_fields=["status", "updated_at"])
        add_history(
            application,
            Application.Status.MATERIALS_REVIEW,
            user=user,
            comment="Материалы съёмки отправлены на рассмотрение.",
        )
    return batch


def accept_materials(application: Application, user, *, comment: str = ""):
    """Принимает материалы контрольным просмотром и создаёт акт приёмки."""
    from apps.documents.services import create_control_act

    batch = getattr(application, "material_batch", None)
    if batch is None or batch.files.count() == 0:
        raise ValidationError("В заявке нет загруженных материалов.")
    if batch.status != MaterialBatch.Status.SUBMITTED:
        raise ValidationError("Материалы не находятся на рассмотрении.")

    with transaction.atomic():
        batch.review_decision = MaterialBatch.ReviewDecision.ACCEPTED
        batch.review_comment = comment
        batch.reviewed_by = user
        batch.reviewed_at = timezone.now()
        batch.save(
            update_fields=[
                "review_decision",
                "review_comment",
                "reviewed_by",
                "reviewed_at",
                "updated_at",
            ]
        )
        create_control_act(
            application,
            user,
            comment=comment or "Материалы приняты по результатам контрольного просмотра.",
        )
    return batch


def refuse_control_act(application: Application, user, *, comment: str):
    """Отказывает в выдаче акта контрольного просмотра с указанием причины."""
    from apps.applications.services import add_history

    batch = getattr(application, "material_batch", None)
    if batch is None or batch.files.count() == 0:
        raise ValidationError("В заявке нет загруженных материалов.")
    if batch.status != MaterialBatch.Status.SUBMITTED:
        raise ValidationError("Материалы не находятся на рассмотрении.")

    with transaction.atomic():
        batch.status = MaterialBatch.Status.READY
        batch.review_decision = MaterialBatch.ReviewDecision.REFUSED
        batch.review_comment = comment
        batch.reviewed_by = user
        batch.reviewed_at = timezone.now()
        batch.save(
            update_fields=[
                "status",
                "review_decision",
                "review_comment",
                "reviewed_by",
                "reviewed_at",
                "updated_at",
            ]
        )
        application.status = Application.Status.ACT_REFUSED
        application.save(update_fields=["status", "updated_at"])
        add_history(
            application,
            Application.Status.ACT_REFUSED,
            user=user,
            comment=comment or "Отказано в выдаче акта контрольного просмотра.",
        )
    return batch

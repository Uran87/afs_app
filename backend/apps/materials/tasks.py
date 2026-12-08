import io

from celery import shared_task
from PIL import Image

from .models import MaterialFile
from .services import _bucket, _client, refresh_batch_status


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def process_material_file(self, file_id: int) -> str:
    try:
        material = MaterialFile.objects.select_related("batch").get(pk=file_id)
    except MaterialFile.DoesNotExist:
        return "missing"

    material.status = MaterialFile.Status.PROCESSING
    material.save(update_fields=["status"])
    metadata = {
        "size_bytes": material.size_bytes,
        "content_type": material.content_type,
        "etag": material.etag,
    }
    try:
        client = _client()
        head = client.head_object(Bucket=_bucket(), Key=material.storage_key)
        metadata["content_length"] = head.get("ContentLength")
        metadata["last_modified"] = str(head.get("LastModified", ""))
        if (
            material.content_type.startswith("image/")
            and material.size_bytes <= 50 * 1024**2
        ):
            obj = client.get_object(Bucket=_bucket(), Key=material.storage_key)
            with Image.open(io.BytesIO(obj["Body"].read())) as image:
                metadata["width"] = image.width
                metadata["height"] = image.height
                metadata["image_format"] = image.format
        material.metadata = metadata
        material.status = MaterialFile.Status.READY
        material.save(update_fields=["metadata", "status"])
    except Exception as exc:  # noqa: BLE001
        material.metadata = {**metadata, "error": str(exc)}
        material.status = MaterialFile.Status.FAILED
        material.save(update_fields=["metadata", "status"])
    finally:
        refresh_batch_status(material.batch)
    return material.status

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Проверяет запись/чтение/удаление объекта в текущем хранилище."

    def handle(self, *args, **options):
        name = "healthcheck/afs-s3-check.txt"
        default_storage.save(name, ContentFile(b"afs-s3-ok"))
        with default_storage.open(name, "rb") as stream:
            content = stream.read()
        default_storage.delete(name)
        if content != b"afs-s3-ok":
            raise RuntimeError("Хранилище вернуло неверные данные.")
        self.stdout.write(self.style.SUCCESS("S3/хранилище: запись, чтение и удаление работают."))

import boto3
from botocore.exceptions import ClientError
from django.conf import settings
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Создаёт S3-бакет и настраивает CORS для браузерной multipart-загрузки."

    def handle(self, *args, **options):
        if not getattr(settings, "USE_S3", False):
            self.stdout.write("USE_S3 выключен — бакет не нужен.")
            return
        client = boto3.client(
            "s3",
            endpoint_url=settings.AWS_S3_ENDPOINT_URL,
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
            region_name=settings.AWS_S3_REGION_NAME,
            use_ssl=settings.AWS_S3_USE_SSL,
        )
        bucket = settings.AWS_STORAGE_BUCKET_NAME
        try:
            client.head_bucket(Bucket=bucket)
            self.stdout.write(self.style.SUCCESS(f"Бакет {bucket} уже существует."))
        except ClientError:
            client.create_bucket(Bucket=bucket)
            self.stdout.write(self.style.SUCCESS(f"Бакет {bucket} создан."))

        origins = getattr(settings, "S3_CORS_ORIGINS", [])
        if origins:
            try:
                client.put_bucket_cors(
                    Bucket=bucket,
                    CORSConfiguration={
                        "CORSRules": [
                            {
                                "AllowedHeaders": ["*"],
                                "AllowedMethods": ["GET", "PUT", "HEAD"],
                                "AllowedOrigins": origins,
                                "ExposeHeaders": ["ETag", "x-amz-request-id"],
                                "MaxAgeSeconds": 3000,
                            }
                        ]
                    },
                )
                self.stdout.write(
                    self.style.SUCCESS(
                        f"CORS настроен для: {', '.join(origins)}"
                    )
                )
            except ClientError as exc:
                self.stderr.write(f"Не удалось настроить CORS: {exc}")

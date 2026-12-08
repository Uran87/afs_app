from unittest.mock import patch

from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import Organization, User
from apps.applications.models import Application
from apps.documents.models import Document, DocumentApproval
from apps.materials.models import (
    MaterialAnnotation,
    MaterialBatch,
    MaterialFile,
    MaterialUpload,
)


class FakeS3Client:
    def create_multipart_upload(self, **kwargs):
        return {"UploadId": "test-upload-id"}

    def generate_presigned_url(self, operation, Params=None, ExpiresIn=3600):
        number = (Params or {}).get("PartNumber", 1)
        return f"https://s3.test/{operation}/{number}"

    def head_object(self, **kwargs):
        return {"ContentLength": 1024, "ETag": '"test-etag"'}

    def complete_multipart_upload(self, **kwargs):
        return {}

    def abort_multipart_upload(self, **kwargs):
        return {}


@override_settings(
    USE_S3=True,
    AWS_STORAGE_BUCKET_NAME="afs",
    AWS_S3_ENDPOINT_URL="http://minio:9000",
    S3_PUBLIC_ENDPOINT_URL="http://localhost:9100",
    AWS_ACCESS_KEY_ID="minioadmin",
    AWS_SECRET_ACCESS_KEY="minioadmin123",
    AWS_S3_REGION_NAME="us-east-1",
    AWS_S3_USE_SSL=False,
)
class MaterialUploadTests(APITestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="ООО Тест", unp="123456789")
        self.kontora = Organization.objects.create(name="Контора", unp="987654321")
        self.applicant = User.objects.create_user(
            username="applicant",
            password="applicant123",
            role=User.Role.APPLICANT,
            organization=self.org,
            full_name="Заявитель Тест",
        )
        self.chief = User.objects.create_user(
            username="chief",
            password="chief123",
            role=User.Role.CHIEF,
            organization=self.kontora,
            full_name="Начальник Тест",
        )
        self.officer = User.objects.create_user(
            username="officer",
            password="officer123",
            role=User.Role.OFFICER,
            organization=self.kontora,
            full_name="Офицер Тест",
        )
        self.application = Application.objects.create(
            registry_number="ЗАЯВ-2027-000001",
            applicant=self.applicant,
            organization=self.org,
            status=Application.Status.APPROVED,
            purpose="Тестовая АФС",
            aircraft_type="БПЛА",
            valid_from="2027-05-01",
            valid_to="2027-05-10",
            area_geojson={
                "type": "Polygon",
                "coordinates": [
                    [
                        [27.5, 53.9],
                        [27.6, 53.9],
                        [27.6, 54.0],
                        [27.5, 54.0],
                        [27.5, 53.9],
                    ]
                ],
            },
            area_ha=100,
            contact_email="user@example.by",
            consent_pd=True,
        )
        self.client.post(
            "/api/auth/login/",
            {"username": "applicant", "password": "applicant123"},
            format="json",
        )

    @patch("apps.materials.tasks.process_material_file.delay")
    @patch("apps.materials.services._client", return_value=FakeS3Client())
    def test_init_presign_complete(self, _client, _delay):
        response = self.client.post(
            f"/api/applications/{self.application.pk}/materials/uploads/",
            {
                "filename": "frame-001.jpg",
                "content_type": "image/jpeg",
                "size_bytes": 1024,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.content)
        data = response.json()
        self.assertEqual(data["part_count"], 1)
        upload_id = data["upload_id"]

        upload = MaterialUpload.objects.get(upload_id=upload_id)
        response = self.client.post(
            f"/api/materials/uploads/{upload.pk}/parts/",
            {"part_numbers": [1]},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertIn("https://s3.test/upload_part/1", response.json()["parts"][0]["url"])

        response = self.client.post(
            f"/api/materials/uploads/{upload.pk}/complete/",
            {"parts": [{"part_number": 1, "etag": "test-etag"}]},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.content)
        self.assertEqual(MaterialFile.objects.count(), 1)
        self.assertEqual(MaterialUpload.objects.get(pk=upload.pk).status, "completed")
        self.assertEqual(MaterialBatch.objects.get(application=self.application).files.count(), 1)

    @patch("apps.materials.services._client", return_value=FakeS3Client())
    def test_batch_list(self, _client):
        response = self.client.get(f"/api/applications/{self.application.pk}/materials/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()["file_count"], 0)

    @patch("apps.materials.tasks.process_material_file.delay")
    @patch("apps.materials.services._client", return_value=FakeS3Client())
    def test_submit_materials_for_review(self, _client, _delay):
        response = self.client.post(
            f"/api/applications/{self.application.pk}/materials/uploads/",
            {
                "filename": "frame-001.jpg",
                "content_type": "image/jpeg",
                "size_bytes": 1024,
            },
            format="json",
        )
        upload = MaterialUpload.objects.get(upload_id=response.json()["upload_id"])
        self.client.post(
            f"/api/materials/uploads/{upload.pk}/complete/",
            {"parts": [{"part_number": 1, "etag": "test-etag"}]},
            format="json",
        )
        MaterialFile.objects.update(status=MaterialFile.Status.READY)
        batch = MaterialBatch.objects.get(application=self.application)
        batch.status = MaterialBatch.Status.READY
        batch.save(update_fields=["status"])

        response = self.client.post(
            f"/api/applications/{self.application.pk}/materials/submit/",
            {},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.application.refresh_from_db()
        batch.refresh_from_db()
        self.assertEqual(self.application.status, Application.Status.MATERIALS_REVIEW)
        self.assertEqual(batch.status, MaterialBatch.Status.SUBMITTED)
        self.assertIsNotNone(batch.submitted_at)
        self.assertEqual(batch.submitted_by, self.applicant)

    def create_materials_for_review(self):
        batch = MaterialBatch.objects.create(
            application=self.application,
            created_by=self.applicant,
            submitted_by=self.applicant,
            submitted_at=timezone.now(),
            status=MaterialBatch.Status.SUBMITTED,
        )
        MaterialFile.objects.create(
            batch=batch,
            original_name="frame-001.jpg",
            content_type="image/jpeg",
            size_bytes=1024,
            storage_key=f"materials/{self.application.pk}/frame-001.jpg",
            status=MaterialFile.Status.READY,
        )
        self.application.status = Application.Status.MATERIALS_REVIEW
        self.application.save(update_fields=["status"])
        self.client.logout()
        self.client.post(
            "/api/auth/login/",
            {"username": "officer", "password": "officer123"},
            format="json",
        )
        return batch

    def test_accept_materials_closes_application_and_issues_act(self):
        batch = self.create_materials_for_review()
        response = self.client.post(
            f"/api/applications/{self.application.pk}/materials/review/",
            {"decision": "accepted", "comment": "Замечаний нет."},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        batch.refresh_from_db()
        self.assertEqual(batch.review_decision, MaterialBatch.ReviewDecision.ACCEPTED)
        self.assertEqual(batch.reviewed_by, self.officer)
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, Application.Status.COMPLETED)

        document = Document.objects.get(
            application=self.application,
            doc_type=Document.Type.CONTROL_ACT,
        )
        self.assertEqual(document.status, Document.Status.ISSUED)
        self.assertTrue(document.pdf_file)
        self.assertTrue(document.pdf_file.storage.exists(document.pdf_file.name))
        self.assertTrue(
            DocumentApproval.objects.filter(document=document).exists()
        )

    def test_refuse_act_requires_comment(self):
        batch = self.create_materials_for_review()
        url = f"/api/applications/{self.application.pk}/materials/review/"

        response = self.client.post(
            url,
            {"decision": "refused", "comment": ""},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        response = self.client.post(
            url,
            {"decision": "refused", "comment": "Не хватает части кадров."},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        batch.refresh_from_db()
        self.application.refresh_from_db()
        self.assertEqual(batch.review_decision, MaterialBatch.ReviewDecision.REFUSED)
        self.assertEqual(self.application.status, Application.Status.ACT_REFUSED)
        self.assertEqual(self.application.history.last().comment, "Не хватает части кадров.")

        self.client.logout()
        self.client.post(
            "/api/auth/login/",
            {"username": "applicant", "password": "applicant123"},
            format="json",
        )
        response = self.client.post(
            f"/api/applications/{self.application.pk}/materials/submit/",
            {},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        batch.refresh_from_db()
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, Application.Status.MATERIALS_REVIEW)
        self.assertEqual(batch.review_decision, "")

    def test_applicant_cannot_review_materials(self):
        self.create_materials_for_review()
        self.client.logout()
        self.client.post(
            "/api/auth/login/",
            {"username": "applicant", "password": "applicant123"},
            format="json",
        )
        response = self.client.post(
            f"/api/applications/{self.application.pk}/materials/review/",
            {"decision": "accepted"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_material_annotations(self):
        batch = MaterialBatch.objects.create(
            application=self.application,
            created_by=self.applicant,
            status=MaterialBatch.Status.READY,
        )
        material = MaterialFile.objects.create(
            batch=batch,
            original_name="frame-001.jpg",
            content_type="image/jpeg",
            size_bytes=1024,
            storage_key=f"materials/{self.application.pk}/annotation.jpg",
            status=MaterialFile.Status.READY,
        )
        self.client.logout()
        self.client.post(
            "/api/auth/login/",
            {"username": "officer", "password": "officer123"},
            format="json",
        )
        response = self.client.post(
            f"/api/materials/files/{material.pk}/annotations/",
            {"comment": "Не хватает перекрытия кадров."},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.content)
        annotation = MaterialAnnotation.objects.get(pk=response.data["id"])
        self.assertEqual(annotation.author, self.officer)
        self.assertFalse(annotation.resolved)

        self.client.logout()
        self.client.post(
            "/api/auth/login/",
            {"username": "applicant", "password": "applicant123"},
            format="json",
        )
        response = self.client.get(
            f"/api/applications/{self.application.pk}/materials/"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        annotations = response.json()["files"][0]["annotations"]
        self.assertEqual(len(annotations), 1)
        self.assertEqual(annotations[0]["comment"], "Не хватает перекрытия кадров.")

        response = self.client.post(
            f"/api/materials/files/{material.pk}/annotations/",
            {"comment": "Попытка заявителя."},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        self.client.logout()
        self.client.post(
            "/api/auth/login/",
            {"username": "officer", "password": "officer123"},
            format="json",
        )
        response = self.client.patch(
            f"/api/materials/annotations/{annotation.pk}/",
            {"resolved": True},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        annotation.refresh_from_db()
        self.assertTrue(annotation.resolved)
        self.assertEqual(annotation.resolved_by, self.officer)

    def test_reviewer_can_view_and_download_materials(self):
        reviewer = User.objects.create_user(
            username="reviewer",
            password="reviewer123",
            role=User.Role.REVIEWER,
            organization=self.kontora,
            full_name="Рецензент Тест",
        )
        batch = MaterialBatch.objects.create(
            application=self.application,
            created_by=self.applicant,
            status=MaterialBatch.Status.SUBMITTED,
        )
        material = MaterialFile.objects.create(
            batch=batch,
            original_name="frame-001.jpg",
            content_type="image/jpeg",
            size_bytes=1024,
            storage_key="materials/frame-001.jpg",
            status=MaterialFile.Status.READY,
        )
        self.client.logout()
        self.client.post(
            "/api/auth/login/",
            {"username": reviewer.username, "password": "reviewer123"},
            format="json",
        )

        response = self.client.get(f"/api/applications/{self.application.pk}/materials/")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertEqual(response.json()["file_count"], 1)

        with patch(
            "apps.materials.views.presign_download",
            return_value="https://s3.test/frame-001.jpg",
        ):
            response = self.client.get(
                f"/api/materials/files/{material.pk}/download-url/"
            )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertEqual(response.json()["url"], "https://s3.test/frame-001.jpg")

    def test_submit_without_materials_returns_400(self):
        response = self.client.post(
            f"/api/applications/{self.application.pk}/materials/submit/",
            {},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

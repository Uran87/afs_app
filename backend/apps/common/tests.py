from datetime import date, timedelta

from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import Organization, User
from apps.applications.models import Application
from apps.materials.models import MaterialBatch, MaterialFile


class ReportTests(APITestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="ООО Отчёт", unp="123456789")
        self.kontora = Organization.objects.create(name="Контора", unp="987654321")
        self.applicant = User.objects.create_user(
            username="report_applicant",
            password="applicant123",
            role=User.Role.APPLICANT,
            organization=self.org,
            full_name="Заявитель Отчёт",
            email="report@example.by",
            phone="+375 29 111-11-11",
        )
        self.officer = User.objects.create_user(
            username="report_officer",
            password="officer123",
            role=User.Role.OFFICER,
            organization=self.kontora,
            full_name="Офицер Отчёт",
        )
        self.first = Application.objects.create(
            registry_number="ЗАЯВ-2026-000101",
            applicant=self.applicant,
            organization=self.org,
            status=Application.Status.IN_REVIEW,
            purpose="Первая заявка",
            aircraft_type="БПЛА",
            valid_from=date(2027, 1, 1),
            valid_to=date(2027, 1, 10),
            area_ha=100,
            contact_email="report@example.by",
            consent_pd=True,
        )
        self.second = Application.objects.create(
            registry_number="ЗАЯВ-2026-000102",
            applicant=self.applicant,
            organization=self.org,
            status=Application.Status.COMPLETED,
            purpose="Вторая заявка",
            aircraft_type="БПЛА",
            valid_from=date(2027, 2, 1),
            valid_to=date(2027, 2, 10),
            area_ha=200,
            contact_email="report@example.by",
            consent_pd=True,
        )
        self.overdue = Application.objects.create(
            registry_number="ЗАЯВ-2026-000103",
            applicant=self.applicant,
            organization=self.org,
            status=Application.Status.IN_REVIEW,
            purpose="Просроченная заявка",
            aircraft_type="БПЛА",
            valid_from=date(2027, 3, 1),
            valid_to=date(2027, 3, 10),
            area_ha=50,
            contact_email="report@example.by",
            consent_pd=True,
            sla_deadline=timezone.now() - timedelta(days=3),
        )
        batch = MaterialBatch.objects.create(
            application=self.second,
            status=MaterialBatch.Status.SUBMITTED,
            created_by=self.applicant,
        )
        MaterialFile.objects.create(
            batch=batch,
            original_name="frame.jpg",
            content_type="image/jpeg",
            size_bytes=1024,
            storage_key="reports/frame.jpg",
            status=MaterialFile.Status.READY,
        )

    def login(self, username, password):
        response = self.client.post(
            "/api/auth/login/",
            {"username": username, "password": password},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)

    def test_summary_and_overdue_filter(self):
        self.login("report_officer", "officer123")
        response = self.client.get("/api/reports/summary/")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertEqual(response.data["total"], 3)
        self.assertEqual(response.data["completed"], 1)
        self.assertEqual(response.data["overdue"], 1)
        self.assertEqual(response.data["materials_file_count"], 1)
        self.assertEqual(response.data["materials_total_bytes"], 1024)

        response = self.client.get("/api/reports/summary/?overdue=1")
        self.assertEqual(response.data["total"], 1)
        self.assertEqual(response.data["overdue"], 1)

    def test_application_csv_export(self):
        self.login("report_officer", "officer123")
        response = self.client.get("/api/reports/applications.csv")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("text/csv", response["Content-Type"])
        self.assertIn("attachment", response["Content-Disposition"])
        content = response.content.decode("utf-8-sig")
        self.assertIn("ЗАЯВ-2026-000101", content)
        self.assertIn("Просроченная заявка", content)
        self.assertIn("да", content)

    def test_applicant_cannot_view_reports(self):
        self.login("report_applicant", "applicant123")
        for url in ["/api/reports/summary/", "/api/reports/applications.csv"]:
            response = self.client.get(url)
            self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class HealthCheckTests(APITestCase):
    def test_health_endpoint_is_public(self):
        response = self.client.get("/api/health/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"status": "ok"})

import shutil
import tempfile
from datetime import date, timedelta

from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import Operator, Organization, User
from apps.applications.models import Application, StatusHistory
from apps.applications.services import reject_stale_revisions
from apps.notifications.models import Notification

MEDIA_ROOT = tempfile.mkdtemp(prefix="afs-test-media-")


@override_settings(MEDIA_ROOT=MEDIA_ROOT, PUBLIC_BASE_URL="http://testserver")
class ApplicationFlowTests(APITestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_ROOT, ignore_errors=True)

    def setUp(self):
        self.org = Organization.objects.create(name="ООО Тест", unp="123456789")
        self.kontora = Organization.objects.create(name="Контора", unp="987654321")
        self.applicant = User.objects.create_user(
            username="applicant",
            password="applicant123",
            role=User.Role.APPLICANT,
            organization=self.org,
            full_name="Заявитель Тест",
            email="applicant@example.by",
            phone="+375 29 111-11-11",
        )
        self.other_applicant = User.objects.create_user(
            username="other",
            password="other123",
            role=User.Role.APPLICANT,
            organization=self.org,
            full_name="Другой Заявитель",
            email="other@example.by",
            phone="+375 29 222-22-22",
        )
        self.officer = User.objects.create_user(
            username="officer_test",
            password="officer123",
            role=User.Role.OFFICER,
            organization=self.kontora,
            full_name="Офицер Тест",
        )
        self.chief = User.objects.create_user(
            username="chief_test",
            password="chief123",
            role=User.Role.CHIEF,
            organization=self.kontora,
            full_name="Начальник Тест",
        )
        self.reviewer = User.objects.create_user(
            username="reviewer_test",
            password="reviewer123",
            role=User.Role.REVIEWER,
            organization=self.kontora,
            full_name="Рецензент Тест",
        )
        self.operator_self = Operator.objects.create(
            organization=self.org,
            user=self.applicant,
            full_name="Заявитель Тест",
            phone="+375 29 111-11-11",
        )
        self.operator_other = Operator.objects.create(
            organization=self.org,
            full_name="Другой Оператор",
            phone="+375 29 222-22-22",
        )
        self.payload = {
            "purpose": "Тестовая аэрофотосъёмка",
            "aircraft_type": "БПЛА",
            "aircraft_reg_number": "EW-001",
            "valid_from": "2027-03-01",
            "valid_to": "2027-03-10",
            "area_geojson": {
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
            "area_ha": 100.5,
            "operator_mode": "self",
            "consent_pd": True,
        }

    def login(self, username, password):
        response = self.client.post(
            "/api/auth/login/",
            {"username": username, "password": password},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        return response

    def test_login_and_me(self):
        self.login("applicant", "applicant123")
        response = self.client.get("/api/auth/me/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["role"], User.Role.APPLICANT)

    def test_unauthenticated_returns_401(self):
        response = self.client.get("/api/applications/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_application_flow(self):
        self.login("applicant", "applicant123")
        response = self.client.post("/api/applications/", self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.content)
        app_id = response.data["id"]
        self.assertEqual(response.data["status"], Application.Status.DRAFT)

        response = self.client.post(f"/api/applications/{app_id}/submit/", {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertEqual(response.data["status"], Application.Status.IN_REVIEW)
        self.assertTrue(response.data["registry_number"].startswith("ЗАЯВ-"))

        self.login("officer_test", "officer123")
        response = self.client.post(
            f"/api/applications/{app_id}/review/",
            {"action": "confirm"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertEqual(
            response.data["status"],
            Application.Status.PERMISSION_APPROVAL,
        )

        self.login("chief_test", "chief123")
        response = self.client.post(
            f"/api/applications/{app_id}/approve/",
            {"comment": "Согласовано"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.content)
        document = response.data
        self.assertEqual(document["status"], "issued")
        self.assertIsNotNone(document["approved_at"])
        self.assertTrue(document["number"].startswith("РАЗР-"))

        application = Application.objects.get(pk=app_id)
        self.assertEqual(application.status, Application.Status.APPROVED)
        document_obj = application.documents.get()
        self.assertTrue(document_obj.pdf_file.name.endswith(".pdf"))
        self.assertTrue(document_obj.pdf_file.storage.exists(document_obj.pdf_file.name))

        response = self.client.get(f"/api/documents/{document['id']}/download/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response["Content-Type"], "application/pdf")

    def test_create_application_with_multipolygon_area(self):
        self.login("applicant", "applicant123")
        payload = {
            **self.payload,
            "area_geojson": {
                "type": "MultiPolygon",
                "coordinates": [
                    [
                        [
                            [27.5, 53.9],
                            [27.6, 53.9],
                            [27.6, 54.0],
                            [27.5, 54.0],
                            [27.5, 53.9],
                        ]
                    ],
                    [
                        [
                            [28.0, 54.0],
                            [28.1, 54.0],
                            [28.1, 54.1],
                            [28.0, 54.1],
                            [28.0, 54.0],
                        ]
                    ],
                ],
            },
        }
        response = self.client.post("/api/applications/", payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.content)
        application = Application.objects.get(pk=response.data["id"])
        self.assertEqual(application.area_geom.geom_type, "MultiPolygon")

    def test_applicant_cannot_approve(self):
        self.login("applicant", "applicant123")
        response = self.client.post("/api/applications/", self.payload, format="json")
        app_id = response.data["id"]
        response = self.client.post(f"/api/applications/{app_id}/approve/", {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_create_with_other_operator(self):
        self.login("applicant", "applicant123")
        payload = {
            **self.payload,
            "operator_mode": "employee",
            "operator": self.operator_other.pk,
        }
        response = self.client.post("/api/applications/", payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.content)
        self.assertEqual(response.data["operator_name"], "Другой Оператор")
        self.assertEqual(response.data["operator_phone"], "+375 29 222-22-22")
        application = Application.objects.get(pk=response.data["id"])
        self.assertEqual(application.operator_id, self.operator_other.pk)
        self.assertEqual(application.operator_name, "Другой Оператор")

    def test_create_rejects_operator_from_other_organization(self):
        foreign_org = Organization.objects.create(name="Чужая организация", unp="777888999")
        foreign_operator = Operator.objects.create(
            organization=foreign_org,
            full_name="Чужой Оператор",
            phone="+375 29 333-33-33",
        )
        self.login("applicant", "applicant123")
        payload = {
            **self.payload,
            "operator_mode": "employee",
            "operator": foreign_operator.pk,
        }
        response = self.client.post("/api/applications/", payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("operator", response.data)

    def test_create_requires_contacts_in_profile(self):
        User.objects.filter(pk=self.applicant.pk).update(email="", phone="")
        self.login("applicant", "applicant123")
        response = self.client.post("/api/applications/", self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("личном кабинете", response.data["detail"])

    def test_create_uses_profile_contacts(self):
        self.login("applicant", "applicant123")
        response = self.client.post("/api/applications/", self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.content)
        self.assertEqual(response.data["contact_email"], "applicant@example.by")
        self.assertEqual(response.data["contact_phone"], "+375 29 111-11-11")

    def test_non_operator_cannot_select_self(self):
        self.login("other", "other123")
        response = self.client.post("/api/applications/", self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("operator_mode", response.data)

    def create_submitted_application(self):
        self.login("applicant", "applicant123")
        response = self.client.post("/api/applications/", self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.content)
        app_id = response.data["id"]
        response = self.client.post(
            f"/api/applications/{app_id}/submit/",
            {},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        return app_id

    def test_officer_return_and_applicant_resubmit(self):
        app_id = self.create_submitted_application()
        self.login("officer_test", "officer123")

        response = self.client.post(
            f"/api/applications/{app_id}/review/",
            {"action": "return", "comment": "Уточните границы участка."},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertEqual(response.data["status"], Application.Status.REVISION_REQUESTED)
        application = Application.objects.get(pk=app_id)
        self.assertEqual(
            application.history.last().comment,
            "Уточните границы участка.",
        )

        self.login("applicant", "applicant123")
        response = self.client.patch(
            f"/api/applications/{app_id}/",
            {"purpose": "Уточнённая цель съёмки"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertEqual(response.data["purpose"], "Уточнённая цель съёмки")

        response = self.client.post(
            f"/api/applications/{app_id}/submit/",
            {},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertEqual(response.data["status"], Application.Status.IN_REVIEW)

    def test_stale_revision_is_rejected_after_five_days(self):
        stale = Application.objects.create(
            applicant=self.applicant,
            organization=self.org,
            status=Application.Status.REVISION_REQUESTED,
            purpose="Просроченная доработка",
            aircraft_type="БПЛА",
            valid_from=date(2027, 5, 1),
            valid_to=date(2027, 5, 5),
            contact_email="stale@example.by",
            consent_pd=True,
        )
        history = StatusHistory.objects.create(
            application=stale,
            status=Application.Status.REVISION_REQUESTED,
            comment="Вернуть на доработку.",
        )
        StatusHistory.objects.filter(pk=history.pk).update(
            created_at=timezone.now() - timedelta(days=6)
        )

        fresh = Application.objects.create(
            applicant=self.applicant,
            organization=self.org,
            status=Application.Status.REVISION_REQUESTED,
            purpose="Свежая доработка",
            aircraft_type="БПЛА",
            valid_from=date(2027, 5, 6),
            valid_to=date(2027, 5, 9),
            contact_email="fresh@example.by",
            consent_pd=True,
        )
        StatusHistory.objects.create(
            application=fresh,
            status=Application.Status.REVISION_REQUESTED,
            comment="Вернуть на доработку.",
        )

        rejected = reject_stale_revisions()

        self.assertEqual(rejected, 1)
        stale.refresh_from_db()
        fresh.refresh_from_db()
        self.assertEqual(stale.status, Application.Status.REJECTED)
        self.assertEqual(fresh.status, Application.Status.REVISION_REQUESTED)

    def test_return_requires_comment(self):
        app_id = self.create_submitted_application()
        self.login("officer_test", "officer123")

        response = self.client.post(
            f"/api/applications/{app_id}/review/",
            {"action": "return", "comment": ""},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("comment", response.data)

    def test_officer_confirm_moves_to_approval(self):
        app_id = self.create_submitted_application()
        self.login("officer_test", "officer123")
        response = self.client.post(
            f"/api/applications/{app_id}/review/",
            {"action": "confirm"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertEqual(
            response.data["status"],
            Application.Status.PERMISSION_APPROVAL,
        )
        application = Application.objects.get(pk=app_id)
        self.assertEqual(application.status, Application.Status.PERMISSION_APPROVAL)

    def test_chief_return_from_approval_notifies_officers(self):
        app_id = self.create_submitted_application()
        self.login("officer_test", "officer123")
        self.client.post(
            f"/api/applications/{app_id}/review/",
            {"action": "confirm"},
            format="json",
        )
        self.login("chief_test", "chief123")

        response = self.client.post(
            f"/api/applications/{app_id}/review/",
            {"action": "return", "comment": ""},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("comment", response.data)

        response = self.client.post(
            f"/api/applications/{app_id}/review/",
            {"action": "return", "comment": "Нужны уточнения по границам."},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertEqual(
            response.data["status"],
            Application.Status.REVISION_REQUESTED,
        )
        self.assertTrue(
            Notification.objects.filter(
                application_id=app_id,
                recipient=self.officer,
                event=Notification.Event.APPLICATION_RETURNED,
            ).exists()
        )

    def test_officer_cannot_return_from_approval(self):
        app_id = self.create_submitted_application()
        self.login("officer_test", "officer123")
        self.client.post(
            f"/api/applications/{app_id}/review/",
            {"action": "confirm"},
            format="json",
        )
        response = self.client.post(
            f"/api/applications/{app_id}/review/",
            {"action": "return", "comment": "Причина"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_applicant_cannot_review_application(self):
        app_id = self.create_submitted_application()
        self.login("applicant", "applicant123")
        response = self.client.post(
            f"/api/applications/{app_id}/review/",
            {"action": "return", "comment": "Причина"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_cannot_edit_registered_application(self):
        app_id = self.create_submitted_application()
        self.login("applicant", "applicant123")
        response = self.client.patch(
            f"/api/applications/{app_id}/",
            {"purpose": "Новая цель"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_chief_can_approve_application_pending_approval(self):
        app_id = self.create_submitted_application()
        self.login("officer_test", "officer123")
        response = self.client.post(
            f"/api/applications/{app_id}/review/",
            {"action": "confirm"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.login("chief_test", "chief123")
        response = self.client.post(
            f"/api/applications/{app_id}/approve/",
            {"comment": "Согласовано"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.content)
        self.assertEqual(Application.objects.get(pk=app_id).status, "approved")

    def test_reviewer_sees_closed_application_and_searches_area(self):
        closed = Application.objects.create(
            applicant=self.applicant,
            organization=self.org,
            status=Application.Status.ARCHIVED,
            purpose="Закрытая заявка",
            aircraft_type="БПЛА",
            valid_from=date(2027, 6, 1),
            valid_to=date(2027, 6, 10),
            area_geojson=self.payload["area_geojson"],
            area_ha=100,
            contact_email="closed@example.by",
            consent_pd=True,
        )
        self.login("reviewer_test", "reviewer123")

        response = self.client.get(f"/api/applications/{closed.pk}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertEqual(response.data["status"], Application.Status.ARCHIVED)

        response = self.client.get("/api/applications/")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertIn(closed.pk, [row["id"] for row in response.data])

        response = self.client.post(
            "/api/applications/search/",
            {"area_geojson": self.payload["area_geojson"]},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertIn(closed.pk, [row["id"] for row in response.data])

        response = self.client.post("/api/applications/", self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_create_blocks_overlap_with_approved_application(self):
        Application.objects.create(
            applicant=self.applicant,
            organization=self.org,
            status=Application.Status.APPROVED,
            purpose="Утверждённая съёмка",
            aircraft_type="БПЛА",
            valid_from=date(2027, 3, 1),
            valid_to=date(2027, 3, 10),
            area_geojson=self.payload["area_geojson"],
            area_ha=100,
            contact_email="approved@example.by",
            consent_pd=True,
        )
        self.login("applicant", "applicant123")
        response = self.client.post("/api/applications/", self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST, response.content)
        self.assertIn("пересекаются", str(response.data))

        non_overlapping = {
            **self.payload,
            "valid_from": "2027-04-01",
            "valid_to": "2027-04-05",
        }
        response = self.client.post(
            "/api/applications/",
            non_overlapping,
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.content)

    def test_submit_blocks_overlap_with_approved_application(self):
        draft = Application.objects.create(
            applicant=self.applicant,
            organization=self.org,
            status=Application.Status.DRAFT,
            purpose="Черновик",
            aircraft_type="БПЛА",
            valid_from=date(2027, 3, 1),
            valid_to=date(2027, 3, 10),
            area_geojson=self.payload["area_geojson"],
            area_ha=100,
            contact_email="draft@example.by",
            consent_pd=True,
        )
        Application.objects.create(
            applicant=self.applicant,
            organization=self.org,
            status=Application.Status.APPROVED,
            purpose="Утверждённая съёмка",
            aircraft_type="БПЛА",
            valid_from=date(2027, 3, 5),
            valid_to=date(2027, 3, 15),
            area_geojson=self.payload["area_geojson"],
            area_ha=100,
            contact_email="approved@example.by",
            consent_pd=True,
        )
        self.login("applicant", "applicant123")
        response = self.client.post(
            f"/api/applications/{draft.pk}/submit/",
            {},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST, response.content)
        self.assertIn("пересекаются", response.data["detail"])

    def test_applicant_searches_only_own_applications_by_area(self):
        own = Application.objects.create(
            applicant=self.applicant,
            organization=self.org,
            status=Application.Status.IN_REVIEW,
            purpose="Своя заявка",
            aircraft_type="БПЛА",
            valid_from=date(2027, 3, 1),
            valid_to=date(2027, 3, 10),
            area_geojson=self.payload["area_geojson"],
            area_ha=100,
            contact_email="own@example.by",
            consent_pd=True,
        )
        Application.objects.create(
            applicant=self.other_applicant,
            organization=self.org,
            status=Application.Status.IN_REVIEW,
            purpose="Чужая заявка",
            aircraft_type="БПЛА",
            valid_from=date(2027, 3, 1),
            valid_to=date(2027, 3, 10),
            area_geojson=self.payload["area_geojson"],
            area_ha=100,
            contact_email="other@example.by",
            consent_pd=True,
        )
        self.login("applicant", "applicant123")
        response = self.client.post(
            "/api/applications/search/",
            {"area_geojson": self.payload["area_geojson"]},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertEqual([row["id"] for row in response.data], [own.pk])

    def test_list_ordering_by_date_and_name(self):
        org_alpha = Organization.objects.create(name="Альфа-Аэро", unp="111222333")
        org_beta = Organization.objects.create(name="Бета-Аэро", unp="444555666")
        older = Application.objects.create(
            applicant=self.applicant,
            organization=org_beta,
            status=Application.Status.IN_REVIEW,
            purpose="Старое заявление",
            aircraft_type="БПЛА",
            valid_from=date(2027, 4, 1),
            valid_to=date(2027, 4, 5),
            contact_email="old@example.by",
        )
        newer = Application.objects.create(
            applicant=self.other_applicant,
            organization=org_alpha,
            status=Application.Status.IN_REVIEW,
            purpose="Новое заявление",
            aircraft_type="БПЛА",
            valid_from=date(2027, 4, 6),
            valid_to=date(2027, 4, 10),
            contact_email="new@example.by",
        )
        Application.objects.filter(pk=older.pk).update(
            created_at=timezone.now() - timedelta(days=1)
        )

        self.login("officer_test", "officer123")
        response = self.client.get("/api/applications/?ordering=-date")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertEqual([row["id"] for row in response.data], [newer.pk, older.pk])

        response = self.client.get("/api/applications/?ordering=name")
        self.assertEqual([row["id"] for row in response.data], [newer.pk, older.pk])

        response = self.client.get("/api/applications/?ordering=-name")
        self.assertEqual([row["id"] for row in response.data], [older.pk, newer.pk])

    def test_other_applicant_cannot_see_application(self):
        self.login("applicant", "applicant123")
        response = self.client.post("/api/applications/", self.payload, format="json")
        app_id = response.data["id"]
        self.client.logout()
        self.login("other", "other123")
        response = self.client.get(f"/api/applications/{app_id}/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_draft_is_visible_only_to_its_applicant(self):
        self.login("applicant", "applicant123")
        response = self.client.post("/api/applications/", self.payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.content)
        app_id = response.data["id"]

        response = self.client.get("/api/applications/")
        self.assertIn(app_id, [row["id"] for row in response.data])

        self.client.logout()
        self.login("officer_test", "officer123")
        response = self.client.get("/api/applications/")
        self.assertNotIn(app_id, [row["id"] for row in response.data])
        response = self.client.get(f"/api/applications/{app_id}/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

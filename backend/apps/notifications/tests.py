from datetime import date, timedelta

from django.core import mail
from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import Organization, User
from apps.applications.models import Application
from apps.notifications.models import Notification
from apps.notifications.services import notify_user


class NotificationTests(APITestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="ООО Тест", unp="123456789")
        self.kontora = Organization.objects.create(name="Контора", unp="987654321")
        self.applicant = User.objects.create_user(
            username="notify_applicant",
            password="applicant123",
            role=User.Role.APPLICANT,
            organization=self.org,
            full_name="Заявитель Тест",
            email="applicant@example.by",
            phone="+375 29 111-11-11",
        )
        self.officer = User.objects.create_user(
            username="notify_officer",
            password="officer123",
            role=User.Role.OFFICER,
            organization=self.kontora,
            full_name="Офицер Тест",
        )
        self.chief = User.objects.create_user(
            username="notify_chief",
            password="chief123",
            role=User.Role.CHIEF,
            organization=self.kontora,
            full_name="Начальник Тест",
        )
        self.application = Application.objects.create(
            applicant=self.applicant,
            organization=self.org,
            status=Application.Status.DRAFT,
            purpose="Тестовая АФС",
            aircraft_type="БПЛА",
            valid_from=date(2027, 9, 1),
            valid_to=date(2027, 9, 10),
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
            contact_email="applicant@example.by",
            contact_phone="+375 29 111-11-11",
            consent_pd=True,
        )

    def login(self, username, password):
        response = self.client.post(
            "/api/auth/login/",
            {"username": username, "password": password},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)

    def test_submission_creates_notification_for_staff(self):
        self.login("notify_applicant", "applicant123")
        response = self.client.post(
            f"/api/applications/{self.application.pk}/submit/",
            {},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)

        self.login("notify_officer", "officer123")
        response = self.client.get("/api/notifications/")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        events = [item["event"] for item in response.data["items"]]
        self.assertIn("application_submitted", events)
        self.assertGreaterEqual(response.data["unread_count"], 1)

        notification = Notification.objects.get(
            recipient=self.officer,
            event=Notification.Event.APPLICATION_SUBMITTED,
        )
        response = self.client.post(f"/api/notifications/{notification.pk}/read/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["is_read"])

        response = self.client.get("/api/notifications/")
        self.assertEqual(response.data["unread_count"], 0)

    def test_notifications_are_isolated_by_user(self):
        self.login("notify_applicant", "applicant123")
        self.client.post(
            f"/api/applications/{self.application.pk}/submit/",
            {},
            format="json",
        )
        self.login("notify_chief", "chief123")
        response = self.client.get("/api/notifications/")
        self.assertGreaterEqual(len(response.data["items"]), 1)

        self.login("notify_applicant", "applicant123")
        response = self.client.get("/api/notifications/")
        self.assertEqual(response.data["items"], [])

    def test_sla_reminder_is_created_once(self):
        self.application.status = Application.Status.IN_REVIEW
        self.application.sla_deadline = timezone.now() - timedelta(days=1)
        self.application.save(update_fields=["status", "sla_deadline"])

        self.login("notify_officer", "officer123")
        response = self.client.get("/api/notifications/")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        events = [item["event"] for item in response.data["items"]]
        self.assertIn("sla_overdue", events)
        count = Notification.objects.filter(
            recipient=self.officer,
            application=self.application,
            event=Notification.Event.SLA_OVERDUE,
        ).count()
        self.assertEqual(count, 1)

        response = self.client.get("/api/notifications/")
        events = [item["event"] for item in response.data["items"]]
        self.assertIn("sla_overdue", events)
        count = Notification.objects.filter(
            recipient=self.officer,
            application=self.application,
            event=Notification.Event.SLA_OVERDUE,
        ).count()
        self.assertEqual(count, 1)

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        DEFAULT_FROM_EMAIL="afs@test.by",
    )
    def test_notification_email_is_sent(self):
        notify_user(
            self.applicant,
            self.application,
            Notification.Event.APPLICATION_RETURNED,
            "Заявление возвращено",
            "Уточните границы участка.",
        )
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Заявление возвращено", mail.outbox[0].subject)
        self.assertIn("Уточните границы участка.", mail.outbox[0].body)
        notification = Notification.objects.get(recipient=self.applicant)
        self.assertIsNotNone(notification.email_sent_at)
        self.assertEqual(notification.email_error, "")

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    )
    def test_notification_email_skipped_without_address(self):
        self.applicant.email = ""
        self.applicant.save(update_fields=["email"])
        notify_user(
            self.applicant,
            self.application,
            Notification.Event.APPLICATION_RETURNED,
            "Заявление возвращено",
            "Уточните границы участка.",
        )
        self.assertEqual(len(mail.outbox), 0)
        notification = Notification.objects.get(recipient=self.applicant)
        self.assertIsNone(notification.email_sent_at)

    def test_read_all_notifications(self):
        Notification.objects.create(
            recipient=self.officer,
            application=self.application,
            event=Notification.Event.MATERIALS_SUBMITTED,
            title="Материалы",
            message="Материалы отправлены.",
        )
        self.login("notify_officer", "officer123")
        response = self.client.post("/api/notifications/read-all/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            Notification.objects.filter(
                recipient=self.officer,
                is_read=False,
            ).count(),
            0,
        )

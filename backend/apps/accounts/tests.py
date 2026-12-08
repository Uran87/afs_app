from datetime import timedelta

from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Aircraft, Operator, Organization, User


class ProfileTests(APITestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="ООО Профиль", unp="333333333")
        self.other_org = Organization.objects.create(name="Другая", unp="444444444")
        self.user = User.objects.create_user(
            username="profile_user",
            password="profile123",
            role=User.Role.APPLICANT,
            organization=self.org,
            full_name="Старое Имя",
            email="old@example.by",
        )
        self.client.post(
            "/api/auth/login/",
            {"username": "profile_user", "password": "profile123"},
            format="json",
        )

    def test_update_own_profile(self):
        response = self.client.patch(
            "/api/auth/me/",
            {
                "full_name": "Новое Имя",
                "email": "new@example.by",
                "phone": "+375 29 123-45-67",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.user.refresh_from_db()
        self.assertEqual(self.user.full_name, "Новое Имя")
        self.assertEqual(self.user.email, "new@example.by")
        self.assertEqual(self.user.phone, "+375 29 123-45-67")

    def test_role_and_organization_are_read_only(self):
        response = self.client.patch(
            "/api/auth/me/",
            {
                "full_name": "Имя",
                "role": User.Role.CHIEF,
                "organization": self.other_org.pk,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.user.refresh_from_db()
        self.assertEqual(self.user.role, User.Role.APPLICANT)
        self.assertEqual(self.user.organization_id, self.org.pk)

    def test_profile_requires_auth(self):
        self.client.logout()
        response = self.client.get("/api/auth/me/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class AdminUserJournalTests(APITestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="Контора", unp="555555555")
        self.admin = User.objects.create_user(
            username="admin_journal",
            password="admin12345",
            role=User.Role.ADMIN,
            organization=self.org,
            full_name="Администратор",
            is_staff=True,
        )
        self.applicant = User.objects.create_user(
            username="applicant_journal",
            password="applicant123",
            role=User.Role.APPLICANT,
            organization=self.org,
            full_name="Заявитель",
        )
        User.objects.create_user(
            username="first_user",
            password="first12345",
            role=User.Role.OFFICER,
            organization=self.org,
            full_name="Алексеев Алексей",
        )
        User.objects.create_user(
            username="second_user",
            password="second12345",
            role=User.Role.CHIEF,
            organization=self.org,
            full_name="Борисов Борис",
        )

    def login(self, username, password):
        response = self.client.post(
            "/api/auth/login/",
            {"username": username, "password": password},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)

    def test_admin_sees_user_journal(self):
        self.login("admin_journal", "admin12345")
        response = self.client.get("/api/admin/users/")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        usernames = {row["username"] for row in response.data}
        self.assertIn("admin_journal", usernames)
        self.assertIn("applicant_journal", usernames)
        self.assertNotIn("auditor", usernames)
        row = next(item for item in response.data if item["username"] == "applicant_journal")
        self.assertEqual(row["role_display"], "Заявитель")
        self.assertEqual(row["organization_name"], "Контора")
        self.assertIn("date_joined", row)
        self.assertIn("last_login", row)

    def test_journal_is_admin_only(self):
        self.login("applicant_journal", "applicant123")
        response = self.client.get("/api/admin/users/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_journal_ordering_by_name_and_date(self):
        self.login("admin_journal", "admin12345")
        older = User.objects.get(username="first_user")
        User.objects.filter(pk=older.pk).update(
            date_joined=timezone.now() - timedelta(days=2)
        )

        response = self.client.get("/api/admin/users/?ordering=name")
        usernames = [row["username"] for row in response.data]
        self.assertLess(usernames.index("first_user"), usernames.index("second_user"))

        response = self.client.get("/api/admin/users/?ordering=-date")
        self.assertEqual(response.data[0]["username"], "second_user")


class OperatorManagementTests(APITestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="ООО Операторы", unp="666666666")
        self.other_org = Organization.objects.create(name="Другая", unp="777777777")
        self.applicant = User.objects.create_user(
            username="operator_applicant",
            password="applicant123",
            role=User.Role.APPLICANT,
            organization=self.org,
            full_name="Заявитель Операторов",
        )
        self.foreign_operator = Operator.objects.create(
            organization=self.other_org,
            full_name="Чужой Оператор",
            phone="+375 29 000-00-01",
        )
        self.admin = User.objects.create_user(
            username="operator_admin",
            password="admin12345",
            role=User.Role.ADMIN,
            organization=self.org,
            is_staff=True,
        )
        self.officer = User.objects.create_user(
            username="operator_officer",
            password="officer123",
            role=User.Role.OFFICER,
            organization=self.org,
        )

    def login(self, username, password):
        response = self.client.post(
            "/api/auth/login/",
            {"username": username, "password": password},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)

    def test_applicant_creates_and_lists_own_operators(self):
        self.login("operator_applicant", "applicant123")
        response = self.client.post(
            "/api/operators/",
            {
                "full_name": "Новый Оператор",
                "phone": "+375 29 123-45-67",
                "link_to_me": True,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.content)
        operator = Operator.objects.get(pk=response.data["id"])
        self.assertEqual(operator.organization_id, self.org.pk)
        self.assertEqual(operator.user_id, self.applicant.pk)

        response = self.client.get("/api/operators/")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        names = {row["full_name"] for row in response.data}
        self.assertIn("Новый Оператор", names)
        self.assertNotIn("Чужой Оператор", names)

    def test_applicant_cannot_edit_foreign_operator(self):
        self.login("operator_applicant", "applicant123")
        response = self.client.patch(
            f"/api/operators/{self.foreign_operator.pk}/",
            {"full_name": "Изменён"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_non_applicant_cannot_manage_operators(self):
        self.login("operator_officer", "officer123")
        response = self.client.get("/api/operators/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_creates_operator_for_organization(self):
        self.login("operator_admin", "admin12345")
        response = self.client.post(
            "/api/operators/",
            {
                "organization": self.other_org.pk,
                "full_name": "Оператор Админа",
                "phone": "+375 29 555-55-55",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.content)
        operator = Operator.objects.get(pk=response.data["id"])
        self.assertEqual(operator.organization_id, self.other_org.pk)


class AdminUserManagementTests(APITestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="Контора", unp="555555555")
        self.admin = User.objects.create_user(
            username="manage_admin",
            password="admin12345",
            role=User.Role.ADMIN,
            organization=self.org,
            is_staff=True,
        )
        self.applicant = User.objects.create_user(
            username="manage_applicant",
            password="applicant123",
            role=User.Role.APPLICANT,
            organization=self.org,
        )

    def login(self, username, password):
        response = self.client.post(
            "/api/auth/login/",
            {"username": username, "password": password},
            format="json",
        )
        return response

    def test_admin_creates_updates_and_blocks_user(self):
        self.login("manage_admin", "admin12345")
        response = self.client.post(
            "/api/admin/users/",
            {
                "username": "new_officer",
                "password": "officer12345",
                "full_name": "Новый Офицер",
                "email": "officer@example.by",
                "phone": "+375 29 111-22-33",
                "role": User.Role.OFFICER,
                "organization": self.org.pk,
                "is_active": True,
                "must_change_password": True,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.content)
        user = User.objects.get(username="new_officer")
        self.assertEqual(user.role, User.Role.OFFICER)
        self.assertTrue(user.check_password("officer12345"))
        self.assertTrue(user.must_change_password)

        response = self.client.patch(
            f"/api/admin/users/{user.pk}/",
            {"full_name": "Обновлённый Офицер", "is_active": False},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        user.refresh_from_db()
        self.assertEqual(user.full_name, "Обновлённый Офицер")
        self.assertFalse(user.is_active)

        response = self.login("new_officer", "officer12345")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_resets_password(self):
        self.login("manage_admin", "admin12345")
        response = self.client.post(
            f"/api/admin/users/{self.applicant.pk}/reset-password/",
            {"new_password": "newpass12345", "must_change_password": True},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        response = self.login("manage_applicant", "newpass12345")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.applicant.refresh_from_db()
        self.assertTrue(self.applicant.must_change_password)

    def test_admin_cannot_block_or_demote_self(self):
        self.login("manage_admin", "admin12345")
        response = self.client.patch(
            f"/api/admin/users/{self.admin.pk}/",
            {"is_active": False},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        response = self.client.patch(
            f"/api/admin/users/{self.admin.pk}/",
            {"role": User.Role.APPLICANT},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_non_admin_cannot_manage_users(self):
        self.login("manage_applicant", "applicant123")
        response = self.client.post(
            "/api/admin/users/",
            {
                "username": "forbidden_user",
                "password": "password123",
                "role": User.Role.APPLICANT,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_audit_journal(self):
        self.login("manage_admin", "admin12345")
        self.client.patch(
            f"/api/admin/users/{self.applicant.pk}/",
            {"phone": "+375 29 000-00-00"},
            format="json",
        )
        response = self.client.get("/api/admin/audit/")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        actions = [item["action"] for item in response.data]
        self.assertIn("user.updated", actions)

        response = self.client.get("/api/admin/audit/?action=user.updated")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertTrue(
            all("user.updated" in item["action"] for item in response.data)
        )

        self.client.logout()
        self.login("manage_applicant", "applicant123")
        response = self.client.get("/api/admin/audit/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class AdminOrganizationTests(APITestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="ООО Организация", unp="888888888")
        self.admin = User.objects.create_user(
            username="org_admin",
            password="admin12345",
            role=User.Role.ADMIN,
            organization=self.org,
            is_staff=True,
        )
        self.applicant = User.objects.create_user(
            username="org_applicant",
            password="applicant123",
            role=User.Role.APPLICANT,
            organization=self.org,
        )
        Operator.objects.create(
            organization=self.org,
            full_name="Оператор Организации",
            phone="+375 29 444-44-44",
        )

    def login(self, username, password):
        response = self.client.post(
            "/api/auth/login/",
            {"username": username, "password": password},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)

    def test_admin_crud_organizations(self):
        self.login("org_admin", "admin12345")
        response = self.client.post(
            "/api/admin/organizations/",
            {"name": "Новая организация", "unp": "999999999", "address": "Минск"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.content)
        organization_id = response.data["id"]

        response = self.client.get("/api/admin/organizations/")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        row = next(item for item in response.data if item["id"] == self.org.pk)
        self.assertEqual(row["users_count"], 2)
        self.assertEqual(row["operators_count"], 1)

        response = self.client.patch(
            f"/api/admin/organizations/{organization_id}/",
            {"name": "Обновлённая организация"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertEqual(response.data["name"], "Обновлённая организация")

        response = self.client.delete(f"/api/admin/organizations/{organization_id}/")
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

    def test_cannot_delete_organization_with_users(self):
        self.login("org_admin", "admin12345")
        response = self.client.delete(f"/api/admin/organizations/{self.org.pk}/")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_organization_admin_is_admin_only(self):
        self.login("org_applicant", "applicant123")
        response = self.client.get("/api/admin/organizations/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class AircraftManagementTests(APITestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="ООО Авиапарк", unp="555000111")
        self.other_org = Organization.objects.create(name="Чужая", unp="555000222")
        self.applicant = User.objects.create_user(
            username="aircraft_applicant",
            password="applicant123",
            role=User.Role.APPLICANT,
            organization=self.org,
        )
        self.officer = User.objects.create_user(
            username="aircraft_officer",
            password="officer123",
            role=User.Role.OFFICER,
            organization=self.org,
        )
        self.foreign_aircraft = Aircraft.objects.create(
            organization=self.other_org,
            aircraft_type="Чужой БПЛА",
            registration_number="EW-000",
        )

    def login(self, username, password):
        response = self.client.post(
            "/api/auth/login/",
            {"username": username, "password": password},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)

    def test_applicant_creates_and_lists_own_aircraft(self):
        self.login("aircraft_applicant", "applicant123")
        response = self.client.post(
            "/api/aircraft/",
            {
                "aircraft_type": "DJI Matrice 300",
                "registration_number": "EW-123",
                "serial_number": "SN-001",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.content)
        aircraft = Aircraft.objects.get(pk=response.data["id"])
        self.assertEqual(aircraft.organization_id, self.org.pk)

        response = self.client.get("/api/aircraft/")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        numbers = {row["registration_number"] for row in response.data}
        self.assertIn("EW-123", numbers)
        self.assertNotIn("EW-000", numbers)

    def test_applicant_cannot_edit_foreign_aircraft(self):
        self.login("aircraft_applicant", "applicant123")
        response = self.client.patch(
            f"/api/aircraft/{self.foreign_aircraft.pk}/",
            {"aircraft_type": "Изменён"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_non_applicant_cannot_manage_aircraft(self):
        self.login("aircraft_officer", "officer123")
        response = self.client.get("/api/aircraft/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

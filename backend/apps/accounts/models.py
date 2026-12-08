from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models


class Organization(models.Model):
    name = models.CharField("Наименование", max_length=255)
    unp = models.CharField("УНП", max_length=20, blank=True)
    address = models.CharField("Адрес", max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Организация"
        verbose_name_plural = "Организации"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class User(AbstractUser):
    class Role(models.TextChoices):
        APPLICANT = "applicant", "Заявитель"
        OFFICER = "officer", "Офицер Конторы"
        CHIEF = "chief", "Начальник Конторы"
        GEODESY = "geodesy", "ГП «Белгеодезия»"
        ADMIN = "admin", "Администратор"
        REVIEWER = "reviewer", "Рецензент"
        AUDITOR = "auditor", "Аудитор"

    role = models.CharField(
        "Роль",
        max_length=20,
        choices=Role.choices,
        default=Role.APPLICANT,
    )
    organization = models.ForeignKey(
        Organization,
        verbose_name="Организация",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="users",
    )
    full_name = models.CharField("ФИО", max_length=255, blank=True)
    phone = models.CharField("Телефон", max_length=50, blank=True)
    must_change_password = models.BooleanField(
        "Требуется смена пароля",
        default=False,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Пользователь"
        verbose_name_plural = "Пользователи"

    def __str__(self) -> str:
        return self.full_name or self.username

    @property
    def display_name(self) -> str:
        return self.full_name or self.get_full_name() or self.username

    @property
    def is_applicant(self) -> bool:
        return self.role == self.Role.APPLICANT

    @property
    def is_officer(self) -> bool:
        return self.role == self.Role.OFFICER

    @property
    def is_chief(self) -> bool:
        return self.role == self.Role.CHIEF

    @property
    def is_geodesy(self) -> bool:
        return self.role == self.Role.GEODESY

    @property
    def is_admin_role(self) -> bool:
        return self.role == self.Role.ADMIN or self.is_superuser

    @property
    def is_reviewer(self) -> bool:
        return self.role == self.Role.REVIEWER

    @property
    def is_auditor(self) -> bool:
        return self.role == self.Role.AUDITOR

    @property
    def is_operator(self) -> bool:
        profile = getattr(self, "operator_profile", None)
        return bool(
            profile
            and profile.organization_id
            and profile.organization_id == self.organization_id
        )


class Aircraft(models.Model):
    organization = models.ForeignKey(
        Organization,
        verbose_name="Организация",
        on_delete=models.CASCADE,
        related_name="aircraft",
    )
    aircraft_type = models.CharField("Тип ВС / БПЛА", max_length=255)
    registration_number = models.CharField("Регистрационный номер", max_length=100)
    serial_number = models.CharField("Серийный номер", max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "БЛА (авиапарк)"
        verbose_name_plural = "БЛА (авиапарк)"
        ordering = ["aircraft_type", "registration_number"]

    def __str__(self) -> str:
        return f"{self.aircraft_type} · {self.registration_number}"


class Operator(models.Model):
    organization = models.ForeignKey(
        Organization,
        verbose_name="Организация",
        on_delete=models.CASCADE,
        related_name="operators",
    )
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        verbose_name="Учётная запись",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="operator_profile",
    )
    full_name = models.CharField("ФИО", max_length=255)
    phone = models.CharField("Телефон", max_length=50, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Оператор БЛА"
        verbose_name_plural = "Операторы БЛА"
        ordering = ["full_name"]

    def __str__(self) -> str:
        return f"{self.full_name} ({self.organization})"

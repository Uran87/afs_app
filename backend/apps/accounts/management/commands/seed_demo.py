from django.core.management.base import BaseCommand

from apps.accounts.models import Aircraft, Operator, Organization, User


DEMO_USERS = [
    {
        "username": "user",
        "password": "user123",
        "full_name": "Иванов Иван Иванович",
        "role": User.Role.APPLICANT,
        "organization": "ООО «Демо-Аэро»",
        "unp": "100000001",
    },
    {
        "username": "officer",
        "password": "officer123",
        "full_name": "Петров Пётр Петрович",
        "role": User.Role.OFFICER,
        "organization": "Контора",
        "unp": "100000002",
    },
    {
        "username": "chief",
        "password": "chief123",
        "full_name": "Сидоров Сергей Сергеевич",
        "role": User.Role.CHIEF,
        "organization": "Контора",
        "unp": "100000002",
    },
    {
        "username": "geodesy",
        "password": "geodesy123",
        "full_name": "Морозова Анна Сергеевна",
        "role": User.Role.GEODESY,
        "organization": "ГП «Белгеодезия»",
        "unp": "100000004",
    },
    {
        "username": "admin",
        "password": "admin123",
        "full_name": "Администратор системы",
        "role": User.Role.ADMIN,
        "organization": "Контора",
        "unp": "100000002",
        "is_staff": True,
        "is_superuser": True,
    },
    {
        "username": "reviewer",
        "password": "reviewer123",
        "full_name": "Рецензент Системы",
        "role": User.Role.REVIEWER,
        "organization": "Контора",
        "unp": "100000002",
    },
]

DEMO_OPERATORS = [
    {
        "organization": "ООО «Демо-Аэро»",
        "full_name": "Иванов Иван Иванович",
        "phone": "+375 (29) 123-45-67",
        "username": "user",
    },
    {
        "organization": "ООО «Демо-Аэро»",
        "full_name": "Сидоренко Олег Петрович",
        "phone": "+375 (29) 765-43-21",
        "username": None,
    },
]


DEMO_AIRCRAFT = [
    {
        "organization": "ООО «Демо-Аэро»",
        "aircraft_type": "DJI Matrice 300 RTK",
        "registration_number": "EW-100",
        "serial_number": "M300-0001",
    },
    {
        "organization": "ООО «Демо-Аэро»",
        "aircraft_type": "БПЛА самолётного типа",
        "registration_number": "EW-200",
        "serial_number": "FW-0002",
    },
]


class Command(BaseCommand):
    help = "Создаёт демонстрационные организации и пользователей."

    def handle(self, *args, **options):
        organizations = {}
        for item in DEMO_USERS:
            name = item["organization"]
            if name not in organizations:
                organizations[name], _ = Organization.objects.get_or_create(
                    name=name,
                    defaults={"unp": item["unp"]},
                )
            user, created = User.objects.get_or_create(
                username=item["username"],
                defaults={
                    "full_name": item["full_name"],
                    "role": item["role"],
                    "organization": organizations[name],
                    "email": f"{item['username']}@example.by",
                    "is_staff": item.get("is_staff", False),
                    "is_superuser": item.get("is_superuser", False),
                },
            )
            user.full_name = item["full_name"]
            user.role = item["role"]
            user.organization = organizations[name]
            user.is_staff = item.get("is_staff", False)
            user.is_superuser = item.get("is_superuser", False)
            # Пароль задаём только при создании. Повторный set_password меняет хеш
            # и инвалидирует активные сессии при каждом рестарте контейнера.
            if created:
                user.set_password(item["password"])
            user.save()
            self.stdout.write(
                self.style.SUCCESS(
                    f"{'создан' if created else 'обновлён'}: {user.username} / {item['password']} ({user.get_role_display()})"
                )
            )

        for item in DEMO_OPERATORS:
            organization = organizations[item["organization"]]
            linked_user = (
                User.objects.filter(username=item["username"]).first()
                if item["username"]
                else None
            )
            operator, created = Operator.objects.get_or_create(
                organization=organization,
                full_name=item["full_name"],
                defaults={
                    "phone": item["phone"],
                    "user": linked_user,
                },
            )
            if created:
                self.stdout.write(
                    self.style.SUCCESS(
                        f"создан оператор: {operator.full_name} ({organization.name})"
                    )
                )

        for item in DEMO_AIRCRAFT:
            organization = organizations[item["organization"]]
            aircraft, created = Aircraft.objects.get_or_create(
                organization=organization,
                registration_number=item["registration_number"],
                defaults={
                    "aircraft_type": item["aircraft_type"],
                    "serial_number": item["serial_number"],
                },
            )
            if created:
                self.stdout.write(
                    self.style.SUCCESS(
                        f"создан БЛА: {aircraft.aircraft_type} "
                        f"({aircraft.registration_number})"
                    )
                )

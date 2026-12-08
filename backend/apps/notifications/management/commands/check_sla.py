from django.core.management.base import BaseCommand

from apps.notifications.services import ensure_sla_notifications


class Command(BaseCommand):
    help = "Создаёт напоминания о приближении и просрочке срока рассмотрения."

    def handle(self, *args, **options):
        created = ensure_sla_notifications()
        self.stdout.write(
            self.style.SUCCESS(f"Создано уведомлений SLA: {created}")
        )

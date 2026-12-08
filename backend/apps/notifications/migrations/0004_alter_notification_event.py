from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("notifications", "0003_alter_notification_event"),
    ]

    operations = [
        migrations.AlterField(
            model_name="notification",
            name="event",
            field=models.CharField(
                choices=[
                    ("application_submitted", "Заявка подана"),
                    ("review_started", "Взято на рассмотрение"),
                    ("application_returned", "Возвращено на доработку"),
                    ("application_rejected", "Отклонено"),
                    ("permission_issued", "Разрешение выдано"),
                    ("materials_submitted", "Материалы отправлены"),
                    ("materials_returned", "Материалы возвращены"),
                    ("materials_accepted", "Материалы приняты"),
                    ("act_approved", "Акт контрольного просмотра сформирован"),
                    ("act_refused", "Отказано в выдаче акта"),
                    ("act_pending", "Акт ожидает утверждения"),
                    ("sla_warning", "Приближается срок рассмотрения"),
                    ("sla_overdue", "Срок рассмотрения просрочен"),
                ],
                max_length=40,
                verbose_name="Событие",
            ),
        ),
    ]

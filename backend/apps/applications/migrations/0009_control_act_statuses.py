from django.db import migrations, models


STATUS_CHOICES = [
    ("draft", "Черновик"),
    ("in_review", "Заявка на рассмотрении"),
    ("permission_approval", "Заявка на утверждении"),
    ("revision_requested", "Отправлено на доработку"),
    ("rejected", "Отклонено"),
    ("approved", "Заявка одобрена"),
    ("materials_pending", "Ожидание материалов"),
    ("materials_review", "АФС на контрольном просмотре"),
    ("act_refused", "Отказано в выдаче акта"),
    ("completed", "Закрыта"),
    ("archived", "Архив"),
    ("withdrawn", "Отозвано"),
    ("expired", "Истекло"),
    ("cancelled", "Отменено"),
]


def merge_act_statuses(apps, schema_editor):
    Application = apps.get_model("applications", "Application")
    StatusHistory = apps.get_model("applications", "StatusHistory")
    for old in ("act_draft", "act_approved"):
        Application.objects.filter(status=old).update(status="completed")
        StatusHistory.objects.filter(status=old).update(status="completed")


class Migration(migrations.Migration):

    dependencies = [
        ("applications", "0008_approved_status"),
    ]

    operations = [
        migrations.RunPython(merge_act_statuses, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="application",
            name="status",
            field=models.CharField(
                choices=STATUS_CHOICES,
                default="draft",
                max_length=32,
                verbose_name="Статус",
            ),
        ),
        migrations.AlterField(
            model_name="statushistory",
            name="status",
            field=models.CharField(
                choices=STATUS_CHOICES,
                max_length=32,
                verbose_name="Статус",
            ),
        ),
    ]

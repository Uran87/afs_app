from django.db import migrations, models


STATUS_CHOICES = [
    ("draft", "Черновик"),
    ("in_review", "Заявка на рассмотрении"),
    ("permission_approval", "Заявка на утверждении"),
    ("revision_requested", "Отправлено на доработку"),
    ("rejected", "Отклонено"),
    ("approved", "Заявка одобрена"),
    ("materials_pending", "Ожидание материалов"),
    ("materials_review", "Материалы съёмки на рассмотрении"),
    ("act_draft", "Проект акта"),
    ("act_approved", "Акт утверждён"),
    ("completed", "Завершено"),
    ("archived", "Архив"),
    ("withdrawn", "Отозвано"),
    ("expired", "Истекло"),
    ("cancelled", "Отменено"),
]


def merge_issued_into_approved(apps, schema_editor):
    Application = apps.get_model("applications", "Application")
    StatusHistory = apps.get_model("applications", "StatusHistory")
    Application.objects.filter(status="permission_issued").update(status="approved")
    StatusHistory.objects.filter(status="permission_issued").update(status="approved")


class Migration(migrations.Migration):

    dependencies = [
        ("applications", "0007_adjust_approval_statuses"),
    ]

    operations = [
        migrations.RunPython(merge_issued_into_approved, migrations.RunPython.noop),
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

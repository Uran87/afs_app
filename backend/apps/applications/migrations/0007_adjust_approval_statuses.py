from django.db import migrations, models


STATUS_MAP = {
    "permission_draft": "permission_approval",
    "permission_approved": "permission_issued",
    "commission_review": "act_draft",
}

STATUS_CHOICES = [
    ("draft", "Черновик"),
    ("in_review", "Заявка на рассмотрении"),
    ("permission_approval", "Заявка на утверждении"),
    ("revision_requested", "Отправлено на доработку"),
    ("rejected", "Отклонено"),
    ("permission_issued", "Разрешение выдано"),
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


def adjust_statuses(apps, schema_editor):
    Application = apps.get_model("applications", "Application")
    StatusHistory = apps.get_model("applications", "StatusHistory")
    for old, new in STATUS_MAP.items():
        Application.objects.filter(status=old).update(status=new)
        StatusHistory.objects.filter(status=old).update(status=new)


class Migration(migrations.Migration):

    dependencies = [
        ("applications", "0006_merge_review_statuses"),
    ]

    operations = [
        migrations.RunPython(adjust_statuses, migrations.RunPython.noop),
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

from django.db import migrations, models


def merge_review_statuses(apps, schema_editor):
    Application = apps.get_model("applications", "Application")
    StatusHistory = apps.get_model("applications", "StatusHistory")
    Application.objects.filter(status__in=["submitted", "registered"]).update(
        status="in_review"
    )
    StatusHistory.objects.filter(status__in=["submitted", "registered"]).update(
        status="in_review"
    )


STATUS_CHOICES = [
    ("draft", "Черновик"),
    ("in_review", "Заявка на рассмотрении"),
    ("revision_requested", "На доработке"),
    ("rejected", "Отклонено"),
    ("permission_draft", "Проект разрешения"),
    ("permission_approval", "На утверждении"),
    ("permission_approved", "Разрешение утверждено"),
    ("permission_issued", "Разрешение выдано"),
    ("materials_pending", "Ожидание материалов"),
    ("materials_review", "Материалы съёмки на рассмотрении"),
    ("act_draft", "Проект акта"),
    ("commission_review", "Рассмотрение комиссией"),
    ("act_approved", "Акт утверждён"),
    ("completed", "Завершено"),
    ("archived", "Архив"),
    ("withdrawn", "Отозвано"),
    ("expired", "Истекло"),
    ("cancelled", "Отменено"),
]


class Migration(migrations.Migration):

    dependencies = [
        ("applications", "0005_application_operator_application_operator_mode_and_more"),
    ]

    operations = [
        migrations.RunPython(merge_review_statuses, migrations.RunPython.noop),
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

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("materials", "0004_materialannotation"),
    ]

    operations = [
        migrations.AlterField(
            model_name="materialbatch",
            name="review_decision",
            field=models.CharField(
                blank=True,
                choices=[
                    ("accepted", "Заявка закрыта, акт сформирован"),
                    ("refused", "Отказано в выдаче акта"),
                    ("returned", "Возвращены на доработку"),
                ],
                max_length=20,
                verbose_name="Решение контрольного просмотра",
            ),
        ),
    ]

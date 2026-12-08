import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0004_remove_commission_role"),
    ]

    operations = [
        migrations.CreateModel(
            name="Aircraft",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "aircraft_type",
                    models.CharField(
                        max_length=255,
                        verbose_name="Тип ВС / БПЛА",
                    ),
                ),
                (
                    "registration_number",
                    models.CharField(
                        max_length=100,
                        verbose_name="Регистрационный номер",
                    ),
                ),
                (
                    "serial_number",
                    models.CharField(
                        blank=True,
                        max_length=100,
                        verbose_name="Серийный номер",
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "organization",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="aircraft",
                        to="accounts.organization",
                        verbose_name="Организация",
                    ),
                ),
            ],
            options={
                "verbose_name": "БЛА (авиапарк)",
                "verbose_name_plural": "БЛА (авиапарк)",
                "ordering": ["aircraft_type", "registration_number"],
            },
        ),
    ]

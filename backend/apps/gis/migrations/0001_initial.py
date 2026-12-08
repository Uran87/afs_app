from django.contrib.gis.db import models as gis_models
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.RunSQL(
            "CREATE EXTENSION IF NOT EXISTS postgis;",
            reverse_sql=migrations.RunSQL.noop,
        ),
        migrations.CreateModel(
            name="MapFeature",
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
                    "layer",
                    models.CharField(
                        choices=[
                            ("base", "Базовая карта"),
                            ("regions", "Регионы"),
                            ("extra", "Дополнительный слой"),
                        ],
                        db_index=True,
                        default="base",
                        max_length=32,
                        verbose_name="Слой",
                    ),
                ),
                ("name", models.CharField(max_length=255, verbose_name="Название")),
                (
                    "kind",
                    models.CharField(blank=True, max_length=64, verbose_name="Тип объекта"),
                ),
                (
                    "geometry",
                    gis_models.GeometryField(
                        srid=4326,
                        spatial_index=True,
                        verbose_name="Геометрия",
                    ),
                ),
                (
                    "properties",
                    models.JSONField(blank=True, default=dict, verbose_name="Свойства"),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={
                "verbose_name": "Объект карты",
                "verbose_name_plural": "Объекты карты",
                "ordering": ["layer", "name"],
            },
        ),
        migrations.CreateModel(
            name="SensitiveObject",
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
                ("name", models.CharField(max_length=255, verbose_name="Название")),
                (
                    "category",
                    models.CharField(blank=True, max_length=128, verbose_name="Категория"),
                ),
                (
                    "secrecy_level",
                    models.CharField(
                        choices=[
                            ("regime", "Режимный"),
                            ("special", "Особорежимный"),
                            ("infrastructure", "Инфраструктура Конторы"),
                        ],
                        default="regime",
                        max_length=32,
                        verbose_name="Уровень",
                    ),
                ),
                (
                    "geometry",
                    gis_models.GeometryField(
                        srid=4326,
                        spatial_index=True,
                        verbose_name="Геометрия",
                    ),
                ),
                (
                    "min_zoom",
                    models.PositiveSmallIntegerField(
                        default=11,
                        verbose_name="Минимальный zoom для показа",
                    ),
                ),
                (
                    "active",
                    models.BooleanField(default=True, verbose_name="Активен"),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={
                "verbose_name": "Режимный объект",
                "verbose_name_plural": "Режимные объекты",
                "ordering": ["name"],
            },
        ),
    ]

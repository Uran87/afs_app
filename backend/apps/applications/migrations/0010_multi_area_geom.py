import django.contrib.gis.db.models
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("applications", "0009_control_act_statuses"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunSQL(
                    sql=(
                        "ALTER TABLE applications_application "
                        "ALTER COLUMN area_geom TYPE geometry(MultiPolygon,4326) "
                        "USING ST_Multi(area_geom);"
                    ),
                    reverse_sql=(
                        "ALTER TABLE applications_application "
                        "ALTER COLUMN area_geom TYPE geometry(Polygon,4326) "
                        "USING ST_GeometryN(area_geom, 1);"
                    ),
                ),
            ],
            state_operations=[
                migrations.AlterField(
                    model_name="application",
                    name="area_geom",
                    field=django.contrib.gis.db.models.MultiPolygonField(
                        blank=True,
                        null=True,
                        srid=4326,
                        spatial_index=True,
                        verbose_name="Полигон (PostGIS)",
                    ),
                ),
            ],
        ),
    ]

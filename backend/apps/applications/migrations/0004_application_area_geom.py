import json

from django.contrib.gis.db.models import PolygonField
from django.contrib.gis.geos import GEOSGeometry
from django.db import migrations


def populate_area_geom(apps, schema_editor):
    Application = apps.get_model("applications", "Application")
    for application in Application.objects.exclude(area_geojson={}):
        try:
            geom = GEOSGeometry(json.dumps(application.area_geojson), srid=4326)
        except Exception:
            continue
        Application.objects.filter(pk=application.pk).update(area_geom=geom)


class Migration(migrations.Migration):
    dependencies = [
        ("applications", "0003_migrate_materials_uploaded"),
        ("mapping", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="application",
            name="area_geom",
            field=PolygonField(
                blank=True,
                null=True,
                srid=4326,
                spatial_index=True,
                verbose_name="Полигон (PostGIS)",
            ),
        ),
        migrations.RunPython(populate_area_geom, migrations.RunPython.noop),
    ]

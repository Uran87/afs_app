import json
from pathlib import Path

from django.contrib.gis.geos import GEOSGeometry
from django.core.management.base import BaseCommand

from apps.gis.models import MapFeature, SensitiveObject


class Command(BaseCommand):
    help = "Загружает демонстрационную базовую карту и режимные объекты."

    def handle(self, *args, **options):
        data_path = Path(__file__).resolve().parents[2] / "data" / "belarus.geojson"
        data = json.loads(data_path.read_text(encoding="utf-8"))
        for feature in data.get("features", []):
            geometry = GEOSGeometry(json.dumps(feature["geometry"]), srid=4326)
            if geometry.geom_type == "Polygon":
                geometry = geometry
            MapFeature.objects.update_or_create(
                name="Республика Беларусь",
                layer=MapFeature.Layer.BASE,
                defaults={
                    "kind": "country",
                    "geometry": geometry,
                    "properties": {"iso": "BLR"},
                },
            )
            self.stdout.write(self.style.SUCCESS("Базовая карта: Беларусь"))

        sensitive_geometry = GEOSGeometry(
            json.dumps(
                {
                    "type": "Polygon",
                    "coordinates": [
                        [
                            [27.48, 53.86],
                            [27.62, 53.86],
                            [27.62, 53.96],
                            [27.48, 53.96],
                            [27.48, 53.86],
                        ]
                    ],
                }
            ),
            srid=4326,
        )
        SensitiveObject.objects.update_or_create(
            name="Демо-режимный объект",
            defaults={
                "category": "Демонстрационный режимный объект",
                "secrecy_level": SensitiveObject.Secrecy.REGIME,
                "geometry": sensitive_geometry,
                "min_zoom": 10,
                "active": True,
            },
        )
        self.stdout.write(self.style.SUCCESS("Режимный объект: демо-полигон"))

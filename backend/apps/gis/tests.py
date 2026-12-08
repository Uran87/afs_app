import json

from django.contrib.gis.geos import GEOSGeometry, MultiPolygon
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import Organization, User
from apps.applications.models import Application
from apps.gis.models import MapFeature, SensitiveObject


def polygon(*coords):
    return GEOSGeometry(
        json.dumps({"type": "Polygon", "coordinates": [list(coords)]}),
        srid=4326,
    )


class MapTileTests(APITestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="ООО Карта", unp="111111111")
        self.kontora = Organization.objects.create(name="Контора", unp="222222222")
        self.applicant = User.objects.create_user(
            username="map_user",
            password="map123",
            role=User.Role.APPLICANT,
            organization=self.org,
        )
        self.officer = User.objects.create_user(
            username="map_officer",
            password="map123",
            role=User.Role.OFFICER,
            organization=self.kontora,
        )
        self.application = Application.objects.create(
            registry_number="ЗАЯВ-2027-900001",
            applicant=self.applicant,
            organization=self.org,
            status=Application.Status.APPROVED,
            purpose="Тест карты",
            aircraft_type="БПЛА",
            valid_from="2027-01-01",
            valid_to="2027-01-10",
            area_geojson={
                "type": "Polygon",
                "coordinates": [
                    [
                        [27.50, 53.88],
                        [27.60, 53.88],
                        [27.60, 53.95],
                        [27.50, 53.95],
                        [27.50, 53.88],
                    ]
                ],
            },
            area_geom=MultiPolygon(
                polygon(
                    (27.50, 53.88),
                    (27.60, 53.88),
                    (27.60, 53.95),
                    (27.50, 53.95),
                    (27.50, 53.88),
                )
            ),
            area_ha=50,
            contact_email="map@example.by",
            consent_pd=True,
        )
        MapFeature.objects.create(
            layer=MapFeature.Layer.BASE,
            name="Тестовая страна",
            kind="country",
            geometry=polygon(
                (23.5, 51.5),
                (32.7, 51.5),
                (32.7, 56.1),
                (23.5, 56.1),
                (23.5, 51.5),
            ),
        )
        SensitiveObject.objects.create(
            name="Тестовый режимный объект",
            category="regime",
            geometry=polygon(
                (27.52, 53.89),
                (27.58, 53.89),
                (27.58, 53.93),
                (27.52, 53.93),
                (27.52, 53.89),
            ),
            min_zoom=10,
        )

    def test_layers_for_applicant_hide_sensitive(self):
        self.client.force_login(self.applicant)
        response = self.client.get("/api/map/layers/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        codes = [layer["code"] for layer in response.json()["layers"]]
        self.assertIn("base", codes)
        self.assertNotIn("sensitive", codes)

    def test_layers_for_officer_do_not_publish_sensitive(self):
        self.client.force_login(self.officer)
        response = self.client.get("/api/map/layers/")
        codes = [layer["code"] for layer in response.json()["layers"]]
        self.assertNotIn("sensitive", codes)

    def test_sensitive_tile_masked_for_applicant(self):
        self.client.force_login(self.applicant)
        response = self.client.get("/api/map/tiles/12/2361/1316.mvt?layer=sensitive")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response["Content-Type"], "application/vnd.mapbox-vector-tile")
        self.assertEqual(response.content, b"")

    def test_sensitive_tile_not_published_for_officer(self):
        self.client.force_login(self.officer)
        response = self.client.get("/api/map/tiles/12/2361/1316.mvt?layer=sensitive")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.content, b"")

    def test_base_and_application_tiles(self):
        self.client.force_login(self.applicant)
        base = self.client.get("/api/map/tiles/5/18/10.mvt?layer=base")
        apps = self.client.get("/api/map/tiles/5/18/10.mvt?layer=applications")
        self.assertEqual(base.status_code, status.HTTP_200_OK)
        self.assertGreater(len(base.content), 0)
        self.assertEqual(apps.status_code, status.HTTP_200_OK)
        self.assertGreater(len(apps.content), 0)

from django.db import connection
from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

MVT_CONTENT_TYPE = "application/vnd.mapbox-vector-tile"
# Режимные объекты временно не публикуются. Ограничения полётов
# отдаются отдельным сервисом Минобороны (MOD) на клиенте.


def _mvt_response(data: bytes, *, private: bool = True) -> HttpResponse:
    response = HttpResponse(bytes(data or b""), content_type=MVT_CONTENT_TYPE)
    response["Cache-Control"] = "private, max-age=30" if private else "public, max-age=300"
    return response


class MapLayersView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        is_applicant = request.user.role == "applicant"
        max_zoom = 12 if is_applicant else 15
        layers = [
            {
                "code": "base",
                "name": "Базовая карта",
                "visible": True,
                "min_zoom": 4,
                "max_zoom": max_zoom,
            },
            {
                "code": "applications",
                "name": "Заявки",
                "visible": True,
                "min_zoom": 5,
                "max_zoom": max_zoom,
            },
        ]
        return Response({"layers": layers, "max_zoom": max_zoom})


class MapTileView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        responses={(200, "application/vnd.mapbox-vector-tile"): OpenApiTypes.BINARY}
    )
    def get(self, request, z: int, x: int, y: int):
        layer = request.query_params.get("layer", "base")
        if layer not in {"base", "applications", "sensitive"}:
            return Response({"detail": "Неизвестный слой."}, status=400)
        if request.user.role == "applicant" and z > 12:
            return _mvt_response(b"", private=True)
        if layer == "sensitive":
            return _mvt_response(b"", private=True)

        with connection.cursor() as cursor:
            if layer == "applications":
                sql = """
                    WITH bounds AS (
                        SELECT ST_TileEnvelope(%s, %s, %s) AS geom
                    ), mvtgeom AS (
                        SELECT a.id,
                               a.registry_number,
                               a.status,
                               a.area_ha,
                               ST_AsMVTGeom(
                                   ST_Transform(a.area_geom, 3857),
                                   bounds.geom,
                                   4096, 256, true
                               ) AS geom
                        FROM applications_application a, bounds
                        WHERE a.area_geom IS NOT NULL
                          AND ST_Intersects(
                              ST_Transform(a.area_geom, 3857),
                              bounds.geom
                          )
                """
                params = [z, x, y]
                if request.user.role == "applicant":
                    sql += " AND a.applicant_id = %s"
                    params.append(request.user.pk)
                sql += """
                    )
                    SELECT ST_AsMVT(mvtgeom, 'applications', 4096, 'geom')
                    FROM mvtgeom
                """
                cursor.execute(sql, params)
            elif layer == "sensitive":
                sql = """
                    WITH bounds AS (
                        SELECT ST_TileEnvelope(%s, %s, %s) AS geom
                    ), mvtgeom AS (
                        SELECT s.id,
                               s.name,
                               s.category,
                               s.secrecy_level,
                               s.min_zoom,
                               ST_AsMVTGeom(
                                   ST_Transform(s.geometry, 3857),
                                   bounds.geom,
                                   4096, 256, true
                               ) AS geom
                        FROM mapping_sensitiveobject s, bounds
                        WHERE s.active = true
                          AND s.min_zoom <= %s
                          AND ST_Intersects(
                              ST_Transform(s.geometry, 3857),
                              bounds.geom
                          )
                    )
                    SELECT ST_AsMVT(mvtgeom, 'sensitive', 4096, 'geom')
                    FROM mvtgeom
                """
                cursor.execute(sql, [z, x, y, z])
            else:
                sql = """
                    WITH bounds AS (
                        SELECT ST_TileEnvelope(%s, %s, %s) AS geom
                    ), mvtgeom AS (
                        SELECT m.id,
                               m.name,
                               m.kind,
                               m.layer,
                               ST_AsMVTGeom(
                                   ST_Transform(m.geometry, 3857),
                                   bounds.geom,
                                   4096, 256, true
                               ) AS geom
                        FROM mapping_mapfeature m, bounds
                        WHERE m.layer IN ('base', 'regions')
                          AND ST_Intersects(
                              ST_Transform(m.geometry, 3857),
                              bounds.geom
                          )
                    )
                    SELECT ST_AsMVT(mvtgeom, 'base', 4096, 'geom')
                    FROM mvtgeom
                """
                cursor.execute(sql, [z, x, y])
            row = cursor.fetchone()

        return _mvt_response(row[0] if row else b"", private=layer == "sensitive")


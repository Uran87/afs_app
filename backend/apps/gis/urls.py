from django.urls import path

from .views import MapLayersView, MapTileView

urlpatterns = [
    path("layers/", MapLayersView.as_view(), name="map-layers"),
    path("tiles/<int:z>/<int:x>/<int:y>.mvt", MapTileView.as_view(), name="map-tile"),
]

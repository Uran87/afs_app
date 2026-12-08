from django.urls import path

from .views import AircraftDetailView, AircraftListCreateView

urlpatterns = [
    path("", AircraftListCreateView.as_view(), name="aircraft"),
    path("<int:pk>/", AircraftDetailView.as_view(), name="aircraft-detail"),
]

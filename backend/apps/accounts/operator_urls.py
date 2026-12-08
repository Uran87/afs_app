from django.urls import path

from .views import OperatorDetailView, OperatorListCreateView

urlpatterns = [
    path("", OperatorListCreateView.as_view(), name="operators"),
    path("<int:pk>/", OperatorDetailView.as_view(), name="operator-detail"),
]

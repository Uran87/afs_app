from django.urls import path

from apps.materials.views import (
    AbortUploadView,
    CompleteUploadView,
    MaterialAnnotationCreateView,
    MaterialAnnotationDetailView,
    MaterialDownloadView,
    PresignPartsView,
)

urlpatterns = [
    path("uploads/<int:pk>/parts/", PresignPartsView.as_view(), name="material-parts"),
    path("uploads/<int:pk>/complete/", CompleteUploadView.as_view(), name="material-complete"),
    path("uploads/<int:pk>/", AbortUploadView.as_view(), name="material-abort"),
    path("files/<int:pk>/download-url/", MaterialDownloadView.as_view(), name="material-download"),
    path(
        "files/<int:pk>/annotations/",
        MaterialAnnotationCreateView.as_view(),
        name="material-annotation-create",
    ),
    path(
        "annotations/<int:pk>/",
        MaterialAnnotationDetailView.as_view(),
        name="material-annotation-detail",
    ),
]

from django.urls import path

from .views import DownloadDocumentView, VerifyDocumentView

urlpatterns = [
    path("<int:pk>/download/", DownloadDocumentView.as_view(), name="document-download"),
    path("verify/<uuid:token>/", VerifyDocumentView.as_view(), name="document-verify"),
]

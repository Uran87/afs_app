from django.urls import path

from apps.materials.views import (
    MaterialBatchView,
    ReviewMaterialsView,
    SubmitMaterialsView,
    UploadInitView,
)

from .views import (
    ApplicationAreaSearchView,
    ApplicationDetailView,
    ApplicationListCreateView,
    ApproveApplicationView,
    ReviewApplicationView,
    SubmitApplicationView,
)

urlpatterns = [
    path("", ApplicationListCreateView.as_view(), name="application-list"),
    path("search/", ApplicationAreaSearchView.as_view(), name="application-search-area"),
    path("<int:pk>/", ApplicationDetailView.as_view(), name="application-detail"),
    path("<int:pk>/submit/", SubmitApplicationView.as_view(), name="application-submit"),
    path("<int:pk>/review/", ReviewApplicationView.as_view(), name="application-review"),
    path("<int:pk>/approve/", ApproveApplicationView.as_view(), name="application-approve"),
    path("<int:pk>/materials/", MaterialBatchView.as_view(), name="application-materials"),
    path(
        "<int:pk>/materials/uploads/",
        UploadInitView.as_view(),
        name="application-material-upload",
    ),
    path(
        "<int:pk>/materials/submit/",
        SubmitMaterialsView.as_view(),
        name="application-material-submit",
    ),
    path(
        "<int:pk>/materials/review/",
        ReviewMaterialsView.as_view(),
        name="application-material-review",
    ),
]

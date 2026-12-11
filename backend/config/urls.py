from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from apps.common.views import HealthView
from apps.documents.views import VerifyDocumentView

urlpatterns = [
    path("api/health/", HealthView.as_view(), name="health"),
    path("admin/", admin.site.urls),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/admin/", include("apps.accounts.admin_urls")),
    path("api/operators/", include("apps.accounts.operator_urls")),
    path("api/aircraft/", include("apps.accounts.aircraft_urls")),
    path("api/notifications/", include("apps.notifications.urls")),
    path("api/reports/", include("apps.common.report_urls")),
    path("api/applications/", include("apps.applications.urls")),
    path("api/documents/", include("apps.documents.urls")),
    path("api/materials/", include("apps.materials.urls")),
    path("api/map/", include("apps.gis.urls")),
    path("api/verify/<uuid:token>/", VerifyDocumentView.as_view(), name="verify-document"),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

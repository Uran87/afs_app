from django.urls import path

from apps.common.views import AdminAuditListView

from .views import (
    AdminOrganizationDetailView,
    AdminOrganizationListCreateView,
    AdminPasswordResetView,
    AdminUserDetailView,
    AdminUserListView,
)

urlpatterns = [
    path("users/", AdminUserListView.as_view(), name="admin-users"),
    path("users/<int:pk>/", AdminUserDetailView.as_view(), name="admin-user-detail"),
    path(
        "users/<int:pk>/reset-password/",
        AdminPasswordResetView.as_view(),
        name="admin-user-reset-password",
    ),
    path(
        "organizations/",
        AdminOrganizationListCreateView.as_view(),
        name="admin-organizations",
    ),
    path(
        "organizations/<int:pk>/",
        AdminOrganizationDetailView.as_view(),
        name="admin-organization-detail",
    ),
    path("audit/", AdminAuditListView.as_view(), name="admin-audit"),
]

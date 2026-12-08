from django.urls import path

from .report_views import ApplicationExportView, ReportSummaryView

urlpatterns = [
    path("summary/", ReportSummaryView.as_view(), name="report-summary"),
    path(
        "applications.csv",
        ApplicationExportView.as_view(),
        name="report-applications-export",
    ),
]

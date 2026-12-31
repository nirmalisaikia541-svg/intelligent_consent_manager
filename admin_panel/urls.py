from django.urls import path

from . import views

app_name = "admin_panel"

urlpatterns = [
    path("dashboard/", views.admin_dashboard_view, name="dashboard"),
    path("purposes/", views.manage_purposes_view, name="purposes"),
    path("purposes/<int:purpose_id>/toggle/", views.toggle_purpose_view, name="toggle_purpose"),
    path("records/", views.view_consent_records_view, name="records"),
    path("audit-logs/", views.view_audit_logs_view, name="audit_logs"),
]

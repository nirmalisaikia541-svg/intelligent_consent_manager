from django.urls import path

from . import views

app_name = "consent"

urlpatterns = [
    path("dashboard/", views.dashboard_view, name="dashboard"),
    path("action/<int:purpose_id>/", views.consent_action_view, name="action"),
    path("history/", views.consent_history_view, name="history"),
]

from django.urls import path

from . import views

app_name = "audit"

urlpatterns = [
    path("logs/", views.my_audit_logs_view, name="my_logs"),
]

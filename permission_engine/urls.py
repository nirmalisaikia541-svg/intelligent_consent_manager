from django.urls import path

from . import views

app_name = "permission_engine"

urlpatterns = [
    path("verify/", views.verify_permission_view, name="verify"),
    path("analyzer/", views.policy_analyzer_view, name="analyzer"),
]

"""Root URL configuration for Intelligent Consent Manager."""

from django.contrib import admin
from django.shortcuts import render
from django.urls import include, path


def home_view(request):
    """Render the Intelligent Consent Manager landing page."""
    return render(request, "home.html")


urlpatterns = [
    path("", home_view, name="home"),
    path("accounts/", include("accounts.urls")),
    path("consent/", include("consent.urls")),
    path("permission/", include("permission_engine.urls")),
    path("audit/", include("audit.urls")),
    path("admin-panel/", include("admin_panel.urls")),
    path("django-admin/", admin.site.urls),
]

from django.contrib import admin

from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    """Read-only Django admin view preserving audit integrity (SRS NFR 4.4)."""

    list_display = ("created_at", "actor_username", "action", "resource", "status", "ip_address")
    list_filter = ("status", "action")
    search_fields = ("actor_username", "action", "resource", "details")
    readonly_fields = (
        "actor",
        "target_user",
        "actor_username",
        "action",
        "resource",
        "status",
        "details",
        "ip_address",
        "created_at",
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

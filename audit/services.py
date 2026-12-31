"""Helper utilities for recording audit logs across all ICM modules."""

from typing import Optional

from django.http import HttpRequest

from .models import AuditLog


def get_client_ip(request: Optional[HttpRequest]) -> Optional[str]:
    """Extract client IP address safely from a Django request."""
    if request is None:
        return None
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def log_audit_event(
    *,
    action: str,
    actor=None,
    target_user=None,
    resource: str = "",
    status: str = AuditLog.Status.SUCCESS,
    details: str = "",
    request: Optional[HttpRequest] = None,
) -> AuditLog:
    """Persist an immutable AuditLog entry (SRS FR-10)."""
    actor_obj = actor if getattr(actor, "is_authenticated", False) else None
    actor_name = getattr(actor_obj, "username", None) or getattr(actor, "username", None) or "anonymous"

    return AuditLog.objects.create(
        actor=actor_obj,
        target_user=target_user,
        actor_username=actor_name[:150],
        action=action[:64],
        resource=resource[:128],
        status=status,
        details=details,
        ip_address=get_client_ip(request),
    )

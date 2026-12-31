"""Role-based access control decorators (SRS FR-03, Section 4.1, Section 7)."""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden

from audit.models import AuditLog
from audit.services import log_audit_event


def role_required(*allowed_roles: str):
    """Restrict a view to authenticated users holding one of the allowed roles."""

    def decorator(view_func):
        @login_required
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            user = request.user
            has_access = user.role in allowed_roles or (
                "ADMIN" in allowed_roles and user.is_superuser
            )
            if not has_access:
                log_audit_event(
                    action="UNAUTHORIZED_ACCESS_ATTEMPT",
                    actor=user,
                    resource=request.path,
                    status=AuditLog.Status.DENIED,
                    details=f"User with role {user.role} attempted to access restricted route {request.path}.",
                    request=request,
                )
                return HttpResponseForbidden(
                    "403 Forbidden: Administrator privileges are required to access this page."
                )
            return view_func(request, *args, **kwargs)

        return _wrapped_view

    return decorator

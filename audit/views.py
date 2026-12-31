"""Views for viewing personal audit history (SRS FR-10)."""

from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import render

from .models import AuditLog


@login_required
def my_audit_logs_view(request):
    """Display audit logs scoped strictly to the currently authenticated user."""
    logs = AuditLog.objects.filter(
        Q(actor=request.user) | Q(target_user=request.user)
    ).select_related("actor", "target_user")[:100]
    return render(request, "audit/logs.html", {"logs": logs})

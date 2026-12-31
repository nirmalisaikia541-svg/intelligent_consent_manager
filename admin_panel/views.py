"""Administrator dashboard, purpose management, consent records, and audit views (SRS FR-03, FR-11, FR-12)."""

from django.contrib import messages
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import role_required
from accounts.models import User
from audit.models import AuditLog
from audit.services import log_audit_event
from consent.models import ConsentPurpose, ConsentRecord
from permission_engine.ml_analyzer import get_model_metrics

from .forms import ConsentPurposeForm


@role_required("ADMIN")
def admin_dashboard_view(request):
    """Render Admin Dashboard with system-wide metrics and recent activities (SRS FR-11)."""
    status_counts_raw = (
        ConsentRecord.objects.values("status").annotate(total=Count("id"))
    )
    status_counts = {item["status"]: item["total"] for item in status_counts_raw}

    context = {
        "total_users": User.objects.count(),
        "total_purposes": ConsentPurpose.objects.filter(is_active=True).count(),
        "total_records": ConsentRecord.objects.count(),
        "granted_count": status_counts.get(ConsentRecord.Status.GRANTED, 0),
        "withdrawn_count": status_counts.get(ConsentRecord.Status.WITHDRAWN, 0),
        "denied_count": status_counts.get(ConsentRecord.Status.DENIED, 0),
        "not_decided_count": status_counts.get(ConsentRecord.Status.NOT_DECIDED, 0),
        "recent_activities": AuditLog.objects.select_related("actor", "target_user")[:15],
        "ml_metrics": get_model_metrics(),
    }
    return render(request, "admin_panel/dashboard.html", context)


@role_required("ADMIN")
def manage_purposes_view(request):
    """List and create Consent Purposes (SRS Objective 8)."""
    if request.method == "POST":
        form = ConsentPurposeForm(request.POST)
        if form.is_valid():
            purpose = form.save()
            log_audit_event(
                action="PURPOSE_CREATED",
                actor=request.user,
                resource=f"purpose:{purpose.code}",
                status=AuditLog.Status.SUCCESS,
                details=f"Admin created consent purpose '{purpose.title}'.",
                request=request,
            )
            messages.success(request, f"Consent purpose '{purpose.title}' created.")
            return redirect("admin_panel:purposes")
    else:
        form = ConsentPurposeForm()

    purposes = ConsentPurpose.objects.all()
    return render(
        request,
        "admin_panel/purposes.html",
        {"purposes": purposes, "form": form},
    )


@role_required("ADMIN")
@require_POST
def toggle_purpose_view(request, purpose_id: int):
    """Activate or deactivate a consent purpose."""
    purpose = get_object_or_404(ConsentPurpose, id=purpose_id)
    purpose.is_active = not purpose.is_active
    purpose.save(update_fields=["is_active", "updated_at"])
    state = "activated" if purpose.is_active else "deactivated"
    log_audit_event(
        action="PURPOSE_TOGGLED",
        actor=request.user,
        resource=f"purpose:{purpose.code}",
        status=AuditLog.Status.INFO,
        details=f"Purpose '{purpose.title}' {state}.",
        request=request,
    )
    messages.info(request, f"Purpose '{purpose.title}' {state}.")
    return redirect("admin_panel:purposes")


@role_required("ADMIN")
def view_consent_records_view(request):
    """View and filter all user consent records (SRS FR-12)."""
    status_filter = request.GET.get("status", "").strip().upper()
    purpose_filter = request.GET.get("purpose", "").strip()

    records = ConsentRecord.objects.select_related("user", "purpose").order_by("-updated_at")
    if status_filter in ConsentRecord.Status.values:
        records = records.filter(status=status_filter)
    if purpose_filter:
        records = records.filter(purpose__code=purpose_filter)

    return render(
        request,
        "admin_panel/records.html",
        {
            "records": records[:200],
            "purposes": ConsentPurpose.objects.all(),
            "status_choices": ConsentRecord.Status.choices,
            "status_filter": status_filter,
            "purpose_filter": purpose_filter,
        },
    )


@role_required("ADMIN")
def view_audit_logs_view(request):
    """View system-wide audit logs for compliance monitoring (SRS FR-10, FR-11)."""
    action_filter = request.GET.get("action", "").strip()
    logs = AuditLog.objects.select_related("actor", "target_user")
    if action_filter:
        logs = logs.filter(action__icontains=action_filter)
    return render(
        request,
        "admin_panel/audit_logs.html",
        {"logs": logs[:200], "action_filter": action_filter},
    )

"""Consent views for user dashboard, consent decisions, and history (SRS FR-04 to FR-08)."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import ConsentHistory, ConsentPurpose
from .services import deny_consent, get_user_purpose_matrix, grant_consent, withdraw_consent


@login_required
def dashboard_view(request):
    """Display available consent purposes and user's current consent statuses."""
    rows, counts = get_user_purpose_matrix(request.user)
    return render(
        request,
        "consent/dashboard.html",
        {
            "purpose_rows": rows,
            "counts": counts,
            "total_purposes": len(rows),
        },
    )


@login_required
@require_POST
def consent_action_view(request, purpose_id: int):
    """Handle Grant, Deny, or Withdraw consent actions with validation."""
    purpose = get_object_or_404(ConsentPurpose, id=purpose_id, is_active=True)
    action = request.POST.get("action", "").strip().upper()
    reason = request.POST.get("reason", "").strip()

    try:
        if action == "GRANT":
            grant_consent(request.user, purpose, reason=reason, request=request)
            messages.success(request, f"Consent GRANTED for '{purpose.title}'.")
        elif action == "DENY":
            deny_consent(request.user, purpose, reason=reason, request=request)
            messages.info(request, f"Consent DENIED for '{purpose.title}'.")
        elif action == "WITHDRAW":
            withdraw_consent(request.user, purpose, reason=reason, request=request)
            messages.warning(request, f"Consent WITHDRAWN for '{purpose.title}'.")
        else:
            messages.error(request, "Invalid consent action submitted.")
    except ValueError as exc:
        messages.error(request, str(exc))

    return redirect("consent:dashboard")


@login_required
def consent_history_view(request):
    """Show chronological consent decision history for the logged-in user (SRS FR-08)."""
    history = ConsentHistory.objects.filter(user=request.user).select_related("purpose")[:100]
    return render(request, "consent/history.html", {"history": history})

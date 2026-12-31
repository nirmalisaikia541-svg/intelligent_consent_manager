"""Authentication views for registration, login, and logout (SRS FR-01, FR-02, FR-10)."""

from django.contrib import messages
from django.contrib.auth import login, logout
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from audit.models import AuditLog
from audit.services import log_audit_event

from .forms import UserLoginForm, UserRegistrationForm


def register_view(request):
    """Register a new USER account with input validation and audit logging."""
    if request.user.is_authenticated:
        return redirect("consent:dashboard")

    if request.method == "POST":
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            log_audit_event(
                action="USER_REGISTERED",
                actor=user,
                target_user=user,
                resource=f"user:{user.username}",
                status=AuditLog.Status.SUCCESS,
                details="New user account registered.",
                request=request,
            )
            login(request, user)
            messages.success(request, f"Welcome, {user.username}! Your account has been created.")
            return redirect("consent:dashboard")
    else:
        form = UserRegistrationForm()

    return render(request, "accounts/register.html", {"form": form})


def login_view(request):
    """Authenticate an existing USER or ADMIN and redirect to their workspace."""
    if request.user.is_authenticated:
        return redirect("admin_panel:dashboard" if request.user.is_admin_role else "consent:dashboard")

    if request.method == "POST":
        form = UserLoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            log_audit_event(
                action="USER_LOGIN",
                actor=user,
                target_user=user,
                resource=f"user:{user.username}",
                status=AuditLog.Status.SUCCESS,
                details=f"Authenticated successfully with role {user.role}.",
                request=request,
            )
            messages.success(request, f"Signed in as {user.username} ({user.role}).")
            next_url = request.POST.get("next") or request.GET.get("next")
            if next_url and next_url.startswith("/"):
                return redirect(next_url)
            return redirect("admin_panel:dashboard" if user.is_admin_role else "consent:dashboard")
        else:
            attempted_username = request.POST.get("username", "unknown")[:150]
            log_audit_event(
                action="FAILED_LOGIN",
                resource=f"user:{attempted_username}",
                status=AuditLog.Status.FAILED,
                details=f"Failed login attempt for username '{attempted_username}'.",
                request=request,
            )
    else:
        form = UserLoginForm(request)

    return render(request, "accounts/login.html", {"form": form})


@require_POST
def logout_view(request):
    """Sign out the current user via POST and record an audit event."""
    if request.user.is_authenticated:
        user = request.user
        log_audit_event(
            action="USER_LOGOUT",
            actor=user,
            target_user=user,
            resource=f"user:{user.username}",
            status=AuditLog.Status.INFO,
            details="User signed out.",
            request=request,
        )
        logout(request)
        messages.info(request, "You have been signed out.")
    return redirect("home")

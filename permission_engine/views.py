"""Views for Permission Engine verification (FR-09) and Hybrid ML+LLM Policy Analyzer."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, render

from accounts.models import User
from audit.models import AuditLog
from audit.services import log_audit_event
from consent.models import ConsentPurpose, PolicyAnalysis

from .engine import verify_permission
from .llm_analyzer import analyze_policy_hybrid
from .ml_analyzer import get_model_metrics
from .sample_policies import SAMPLE_POLICIES


@login_required
def verify_permission_view(request):
    """Interactive Permission Engine tester implementing SRS FR-09."""
    purposes = ConsentPurpose.objects.filter(is_active=True)
    # Admins can verify permission for any user; regular users can only verify their own consent (Security NFR).
    selectable_users = User.objects.order_by("username") if request.user.is_admin_role else User.objects.filter(id=request.user.id)

    decision = None
    selected_purpose_code = ""
    selected_user_id = request.user.id
    request_context = ""

    if request.method == "POST":
        selected_purpose_code = request.POST.get("purpose_code", "").strip()
        request_context = request.POST.get("request_context", "").strip()

        target_user = request.user
        if request.user.is_admin_role and request.POST.get("target_user_id"):
            target_user = get_object_or_404(User, id=request.POST.get("target_user_id"))
            selected_user_id = target_user.id

        if not selected_purpose_code:
            messages.error(request, "Please select a consent purpose to verify.")
        else:
            decision = verify_permission(
                user=target_user,
                purpose_code=selected_purpose_code,
                request_context=request_context,
                actor=request.user,
                http_request=request,
            )

    return render(
        request,
        "permission_engine/verify.html",
        {
            "purposes": purposes,
            "selectable_users": selectable_users,
            "selected_purpose_code": selected_purpose_code,
            "selected_user_id": selected_user_id,
            "request_context": request_context,
            "decision": decision,
        },
    )


@login_required
def policy_analyzer_view(request):
    """AI/ML + LLM Privacy Policy & Consent Banner Analyzer view."""
    analysis_result = None
    policy_title = ""
    policy_text = ""
    provider = "auto"

    sample_key = request.GET.get("sample", "").strip()
    if sample_key in SAMPLE_POLICIES:
        policy_title = SAMPLE_POLICIES[sample_key]["title"]
        policy_text = SAMPLE_POLICIES[sample_key]["text"]

    if request.method == "POST":
        policy_title = request.POST.get("policy_title", "").strip() or "Custom Privacy Policy"
        policy_text = request.POST.get("policy_text", "").strip()
        provider = request.POST.get("provider", "auto").strip()
        api_key = request.POST.get("api_key", "").strip()

        if len(policy_text) < 20:
            messages.error(request, "Please enter at least 20 characters of privacy policy or consent text.")
        else:
            analysis_result = analyze_policy_hybrid(
                policy_title=policy_title,
                policy_text=policy_text,
                provider=provider,
                api_key=api_key,
            )
            PolicyAnalysis.objects.create(
                user=request.user,
                policy_title=analysis_result["policy_title"],
                policy_text=policy_text,
                overall_risk_score=analysis_result["overall_risk_score"],
                risk_level=analysis_result["risk_level"],
                recommended_action=analysis_result["recommended_action"],
                summary=analysis_result["summary"],
                dark_patterns_json=analysis_result["dark_patterns"],
                clauses_json=analysis_result["clauses"],
                analysis_mode=analysis_result["analysis_mode"],
            )
            log_audit_event(
                action="POLICY_ANALYZED",
                actor=request.user,
                target_user=request.user,
                resource=f"policy:{analysis_result['policy_title'][:60]}",
                status=AuditLog.Status.INFO,
                details=(
                    f"Risk={analysis_result['overall_risk_score']}/100 ({analysis_result['risk_level']}); "
                    f"Mode={analysis_result['analysis_mode']}"
                ),
                request=request,
            )
            messages.success(request, "Policy analyzed and saved to your analysis history.")

    recent_analyses = PolicyAnalysis.objects.filter(user=request.user)[:8]
    return render(
        request,
        "permission_engine/policy_analyzer.html",
        {
            "policy_title": policy_title,
            "policy_text": policy_text,
            "provider": provider,
            "analysis_result": analysis_result,
            "recent_analyses": recent_analyses,
            "ml_metrics": get_model_metrics(),
            "samples": SAMPLE_POLICIES,
        },
    )

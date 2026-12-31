"""Core Permission Engine implementing SRS FR-09 with ML context risk scoring."""

from dataclasses import dataclass
from typing import List, Optional

from django.http import HttpRequest
from django.utils import timezone

from audit.models import AuditLog
from audit.services import log_audit_event
from consent.models import ConsentPurpose, ConsentRecord

from .ml_analyzer import classify_clause, detect_dark_patterns


@dataclass
class PermissionDecision:
    allowed: bool
    purpose_code: str
    purpose_title: str
    consent_status: str
    consent_status_label: str
    reason: str
    ml_category: str
    ml_risk_score: int
    warnings: List[str]


def verify_permission(
    *,
    user,
    purpose_code: str,
    request_context: str = "",
    actor=None,
    http_request: Optional[HttpRequest] = None,
) -> PermissionDecision:
    """
    Automatically determine whether a requested data use is allowed (SRS FR-09).

    Decision rules:
    1. Purpose must exist and be active.
    2. User must hold an explicit ConsentRecord with status == GRANTED.
    3. If expires_at is set and in the past, permission is denied.
    4. ML risk classifier evaluates optional request_context to surface warnings.
    5. Every verification call is recorded in the AuditLog (FR-10).
    """
    actor = actor or user
    warnings: List[str] = []

    ml_category = "LOW_RISK"
    ml_risk_score = 15
    if request_context.strip():
        clause_eval = classify_clause(request_context.strip())
        ml_category = clause_eval.category
        ml_risk_score = clause_eval.risk_score
        dark_findings = detect_dark_patterns(request_context.strip())
        for finding in dark_findings:
            warnings.append(f"Dark pattern detected in request context: {finding.pattern_name}")
        if ml_category in ("HIGH_RISK_SHARING", "DARK_PATTERN"):
            warnings.append(
                f"ML Risk Classifier flagged request context as {clause_eval.category_label} "
                f"(risk score {ml_risk_score}/100)."
            )

    try:
        purpose = ConsentPurpose.objects.get(code=purpose_code)
    except ConsentPurpose.DoesNotExist:
        decision = PermissionDecision(
            allowed=False,
            purpose_code=purpose_code,
            purpose_title=purpose_code,
            consent_status="NOT_FOUND",
            consent_status_label="NOT FOUND",
            reason=f"Consent purpose '{purpose_code}' does not exist.",
            ml_category=ml_category,
            ml_risk_score=ml_risk_score,
            warnings=warnings,
        )
        _log_permission_check(actor=actor, target_user=user, decision=decision, http_request=http_request)
        return decision

    if not purpose.is_active:
        decision = PermissionDecision(
            allowed=False,
            purpose_code=purpose.code,
            purpose_title=purpose.title,
            consent_status="INACTIVE",
            consent_status_label="INACTIVE",
            reason=f"Purpose '{purpose.title}' is currently inactive.",
            ml_category=ml_category,
            ml_risk_score=ml_risk_score,
            warnings=warnings,
        )
        _log_permission_check(actor=actor, target_user=user, decision=decision, http_request=http_request)
        return decision

    record = ConsentRecord.objects.filter(user=user, purpose=purpose).first()
    status = record.status if record else ConsentRecord.Status.NOT_DECIDED
    status_label = ConsentRecord.Status(status).label

    if record is None or status != ConsentRecord.Status.GRANTED:
        reason_map = {
            ConsentRecord.Status.NOT_DECIDED: "User has not granted consent yet (NOT DECIDED).",
            ConsentRecord.Status.DENIED: "User explicitly DENIED consent for this purpose.",
            ConsentRecord.Status.WITHDRAWN: "User previously WITHDREW consent for this purpose.",
        }
        decision = PermissionDecision(
            allowed=False,
            purpose_code=purpose.code,
            purpose_title=purpose.title,
            consent_status=status,
            consent_status_label=status_label,
            reason=reason_map.get(status, "Consent is not granted."),
            ml_category=ml_category,
            ml_risk_score=ml_risk_score,
            warnings=warnings,
        )
        _log_permission_check(actor=actor, target_user=user, decision=decision, http_request=http_request)
        return decision

    if record.expires_at and record.expires_at <= timezone.now():
        decision = PermissionDecision(
            allowed=False,
            purpose_code=purpose.code,
            purpose_title=purpose.title,
            consent_status="EXPIRED",
            consent_status_label="EXPIRED",
            reason="User consent has expired and must be renewed.",
            ml_category=ml_category,
            ml_risk_score=ml_risk_score,
            warnings=warnings,
        )
        _log_permission_check(actor=actor, target_user=user, decision=decision, http_request=http_request)
        return decision

    decision = PermissionDecision(
        allowed=True,
        purpose_code=purpose.code,
        purpose_title=purpose.title,
        consent_status=status,
        consent_status_label=status_label,
        reason=f"Permission ALLOWED: active GRANTED consent recorded at {record.decided_at:%Y-%m-%d %H:%M}.",
        ml_category=ml_category,
        ml_risk_score=ml_risk_score,
        warnings=warnings,
    )
    _log_permission_check(actor=actor, target_user=user, decision=decision, http_request=http_request)
    return decision


def _log_permission_check(*, actor, target_user, decision: PermissionDecision, http_request: Optional[HttpRequest]):
    """Write a structured AuditLog entry for each Permission Engine verification."""
    log_audit_event(
        action="PERMISSION_CHECK",
        actor=actor,
        target_user=target_user,
        resource=f"purpose:{decision.purpose_code}",
        status=AuditLog.Status.SUCCESS if decision.allowed else AuditLog.Status.DENIED,
        details=(
            f"Allowed={decision.allowed}; ConsentStatus={decision.consent_status}; "
            f"MLRisk={decision.ml_risk_score}/100 ({decision.ml_category}). {decision.reason}"
        ),
        request=http_request,
    )

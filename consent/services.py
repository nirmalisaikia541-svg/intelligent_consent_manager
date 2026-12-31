"""Business logic services for Consent Management (SRS FR-04 through FR-08)."""

from typing import Optional

from django.db import transaction
from django.http import HttpRequest
from django.utils import timezone

from audit.models import AuditLog
from audit.services import log_audit_event

from .models import ConsentHistory, ConsentPurpose, ConsentRecord


def _apply_consent_transition(
    *,
    user,
    purpose: ConsentPurpose,
    target_status: str,
    reason: str = "",
    request: Optional[HttpRequest] = None,
) -> ConsentRecord:
    """Atomically update ConsentRecord, append ConsentHistory, and write an AuditLog."""
    now = timezone.now()
    with transaction.atomic():
        record, _created = ConsentRecord.objects.select_for_update().get_or_create(
            user=user,
            purpose=purpose,
            defaults={"status": ConsentRecord.Status.NOT_DECIDED},
        )
        previous_status = record.status

        if target_status == ConsentRecord.Status.WITHDRAWN and previous_status != ConsentRecord.Status.GRANTED:
            raise ValueError("Only previously GRANTED consent can be withdrawn.")

        record.status = target_status
        record.notes = reason[:255]
        if target_status in (ConsentRecord.Status.GRANTED, ConsentRecord.Status.DENIED):
            record.decided_at = now
            record.withdrawn_at = None
        elif target_status == ConsentRecord.Status.WITHDRAWN:
            record.withdrawn_at = now
        record.save()

        ConsentHistory.objects.create(
            user=user,
            purpose=purpose,
            previous_status=previous_status,
            new_status=target_status,
            reason=reason[:255],
        )

        action_map = {
            ConsentRecord.Status.GRANTED: "CONSENT_GRANTED",
            ConsentRecord.Status.DENIED: "CONSENT_DENIED",
            ConsentRecord.Status.WITHDRAWN: "CONSENT_WITHDRAWN",
        }
        log_audit_event(
            action=action_map.get(target_status, "CONSENT_UPDATED"),
            actor=user,
            target_user=user,
            resource=f"purpose:{purpose.code}",
            status=AuditLog.Status.SUCCESS,
            details=f"Consent changed from {previous_status} to {target_status}. {reason}".strip(),
            request=request,
        )
        return record


def grant_consent(user, purpose: ConsentPurpose, reason: str = "", request: Optional[HttpRequest] = None) -> ConsentRecord:
    """Grant consent for a specific purpose (SRS FR-05)."""
    return _apply_consent_transition(
        user=user,
        purpose=purpose,
        target_status=ConsentRecord.Status.GRANTED,
        reason=reason,
        request=request,
    )


def deny_consent(user, purpose: ConsentPurpose, reason: str = "", request: Optional[HttpRequest] = None) -> ConsentRecord:
    """Explicitly deny consent for a specific purpose (SRS FR-07)."""
    return _apply_consent_transition(
        user=user,
        purpose=purpose,
        target_status=ConsentRecord.Status.DENIED,
        reason=reason,
        request=request,
    )


def withdraw_consent(user, purpose: ConsentPurpose, reason: str = "", request: Optional[HttpRequest] = None) -> ConsentRecord:
    """Withdraw previously granted consent and record withdrawal timestamp (SRS FR-06)."""
    return _apply_consent_transition(
        user=user,
        purpose=purpose,
        target_status=ConsentRecord.Status.WITHDRAWN,
        reason=reason,
        request=request,
    )


def get_user_purpose_matrix(user):
    """Return all active purposes paired with the user's current ConsentRecord (or virtual NOT DECIDED)."""
    purposes = list(ConsentPurpose.objects.filter(is_active=True))
    existing = {
        rec.purpose_id: rec
        for rec in ConsentRecord.objects.filter(user=user, purpose__in=purposes).select_related("purpose")
    }
    rows = []
    counts = {
        "GRANTED": 0,
        "DENIED": 0,
        "WITHDRAWN": 0,
        "NOT_DECIDED": 0,
    }
    for purpose in purposes:
        record = existing.get(purpose.id)
        status = record.status if record else ConsentRecord.Status.NOT_DECIDED
        counts[status] = counts.get(status, 0) + 1
        rows.append(
            {
                "purpose": purpose,
                "record": record,
                "status": status,
                "status_label": ConsentRecord.Status(status).label,
            }
        )
    return rows, counts

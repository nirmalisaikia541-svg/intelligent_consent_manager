"""Consent data models implementing SRS FR-04 through FR-08."""

from django.conf import settings
from django.db import models


class ConsentPurpose(models.Model):
    """Data-use purpose managed by administrators (SRS FR-04, Objective 8)."""

    class RiskLevel(models.TextChoices):
        LOW = "LOW", "Low"
        MEDIUM = "MEDIUM", "Medium"
        HIGH = "HIGH", "High"

    code = models.SlugField(max_length=64, unique=True)
    title = models.CharField(max_length=120)
    description = models.TextField()
    data_category = models.CharField(max_length=120, default="General Profile Data")
    retention_period = models.CharField(max_length=80, default="12 months")
    risk_level = models.CharField(
        max_length=16,
        choices=RiskLevel.choices,
        default=RiskLevel.LOW,
    )
    is_mandatory = models.BooleanField(
        default=False,
        help_text="Essential service purposes may still be tracked explicitly.",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["title"]

    def __str__(self) -> str:
        return f"{self.title} ({self.code})"


class ConsentRecord(models.Model):
    """Current consent state for a (user, purpose) pair (SRS FR-05, FR-06, FR-07)."""

    class Status(models.TextChoices):
        GRANTED = "GRANTED", "GRANTED"
        DENIED = "DENIED", "DENIED"
        WITHDRAWN = "WITHDRAWN", "WITHDRAWN"
        NOT_DECIDED = "NOT_DECIDED", "NOT DECIDED"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="consent_records",
    )
    purpose = models.ForeignKey(
        ConsentPurpose,
        on_delete=models.CASCADE,
        related_name="consent_records",
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.NOT_DECIDED,
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    withdrawn_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    notes = models.CharField(max_length=255, blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("user", "purpose")
        ordering = ["purpose__title"]

    def __str__(self) -> str:
        return f"{self.user.username} -> {self.purpose.code}: {self.status}"


class ConsentHistory(models.Model):
    """Immutable chronological history of user consent decisions (SRS FR-08)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="consent_history",
    )
    purpose = models.ForeignKey(
        ConsentPurpose,
        on_delete=models.CASCADE,
        related_name="history_entries",
    )
    previous_status = models.CharField(max_length=16, choices=ConsentRecord.Status.choices)
    new_status = models.CharField(max_length=16, choices=ConsentRecord.Status.choices)
    reason = models.CharField(max_length=255, blank=True, default="")
    changed_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-changed_at"]
        verbose_name_plural = "Consent Histories"

    def __str__(self) -> str:
        return f"{self.user.username} | {self.purpose.code}: {self.previous_status} -> {self.new_status}"


class PolicyAnalysis(models.Model):
    """Saved AI/ML + LLM privacy policy or consent-banner analysis."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="policy_analyses",
    )
    policy_title = models.CharField(max_length=160)
    policy_text = models.TextField()
    overall_risk_score = models.IntegerField()
    risk_level = models.CharField(max_length=24)
    recommended_action = models.CharField(max_length=64)
    summary = models.TextField()
    dark_patterns_json = models.JSONField(default=list)
    clauses_json = models.JSONField(default=list)
    analysis_mode = models.CharField(max_length=48, default="ML + Heuristic Fallback")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "Policy Analyses"

    def __str__(self) -> str:
        return f"{self.policy_title} ({self.risk_level} - {self.overall_risk_score}/100)"

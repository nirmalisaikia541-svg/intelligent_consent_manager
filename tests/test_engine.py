"""Pytest unit tests for the Permission Engine and AI/ML + LLM integration."""

from unittest.mock import patch

import pytest

from accounts.models import User
from audit.models import AuditLog
from consent.models import ConsentPurpose, ConsentRecord
from consent.services import deny_consent, grant_consent, withdraw_consent
from permission_engine.engine import verify_permission
from permission_engine.llm_analyzer import analyze_policy_hybrid
from permission_engine.ml_analyzer import analyze_policy_ml, detect_dark_patterns


@pytest.fixture
def sample_user_and_purpose(db):
    """Create a test user and active consent purpose in the test database."""
    user = User.objects.create_user(
        username="pytest_user",
        email="pytest@icm.local",
        password="StrongPassword!123",
        role=User.Role.USER,
    )
    purpose = ConsentPurpose.objects.create(
        code="service_analytics",
        title="Product Performance Analytics",
        description="Collect anonymized diagnostics to improve reliability.",
        risk_level=ConsentPurpose.RiskLevel.MEDIUM,
    )
    return user, purpose


@pytest.mark.django_db
def test_grant_consent_allows_permission_and_logs_audit(sample_user_and_purpose):
    """Test 1: Granting consent permits data access and creates a SUCCESS audit entry."""
    user, purpose = sample_user_and_purpose
    grant_consent(user, purpose, reason="User opted in via dashboard")

    decision = verify_permission(
        user=user,
        purpose_code="service_analytics",
        request_context="Collect anonymized page load timing metrics.",
    )

    assert decision.allowed is True
    assert decision.consent_status == ConsentRecord.Status.GRANTED
    assert AuditLog.objects.filter(action="PERMISSION_CHECK", status=AuditLog.Status.SUCCESS).exists()


@pytest.mark.django_db
def test_withdraw_consent_blocks_permission(sample_user_and_purpose):
    """Test 2: Withdrawing previously granted consent revokes permission immediately."""
    user, purpose = sample_user_and_purpose
    grant_consent(user, purpose)
    record = withdraw_consent(user, purpose, reason="User withdrew consent")

    decision = verify_permission(user=user, purpose_code="service_analytics")

    assert record.withdrawn_at is not None
    assert decision.allowed is False
    assert decision.consent_status == ConsentRecord.Status.WITHDRAWN


@pytest.mark.django_db
def test_not_decided_and_denied_consent_block_permission(sample_user_and_purpose):
    """Test 3: Both NOT_DECIDED and DENIED consent states block data access."""
    user, purpose = sample_user_and_purpose

    initial_decision = verify_permission(user=user, purpose_code="service_analytics")
    assert initial_decision.allowed is False
    assert initial_decision.consent_status == ConsentRecord.Status.NOT_DECIDED

    deny_consent(user, purpose, reason="Explicitly declined")
    denied_decision = verify_permission(user=user, purpose_code="service_analytics")
    assert denied_decision.allowed is False
    assert denied_decision.consent_status == ConsentRecord.Status.DENIED


def test_ml_classifier_ranks_high_risk_policy_above_low_risk():
    """Test 4: Classical ML classifier assigns a higher risk score to data-broker sharing."""
    low_risk = analyze_policy_ml(
        "Privacy-First App",
        "We collect only your email for login security and never sell or share your personal data. "
        "You can withdraw consent or delete your account anytime.",
    )
    high_risk = analyze_policy_ml(
        "AdBroker App",
        "We share your personal identifiers and browsing profile with third-party data brokers and ad networks. "
        "Your behavioral data is retained indefinitely even after account closure.",
    )

    assert high_risk["overall_risk_score"] > low_risk["overall_risk_score"]
    assert high_risk["risk_level"] in {"HIGH", "CRITICAL"}
    assert low_risk["risk_level"] in {"LOW", "MEDIUM"}


def test_dark_pattern_detector_flags_manipulative_consent_tactics():
    """Test 5: Dark-pattern detector catches pre-selected consent and confirmshaming."""
    banner_text = (
        "Marketing checkboxes are pre-selected by default unless you uncheck every partner. "
        "No thanks, I hate saving money and prefer paying full price."
    )
    findings = detect_dark_patterns(banner_text)
    pattern_names = {item.pattern_name for item in findings}

    assert "Pre-Selected Consent" in pattern_names
    assert "Confirmshaming" in pattern_names


def test_hybrid_analyzer_offline_fallback_and_mocked_gemini():
    """Test 6: Hybrid analyzer supports offline synthesis and mocked Gemini LLM responses."""
    offline_result = analyze_policy_hybrid(
        policy_title="Offline Policy",
        policy_text="We use strictly necessary session cookies for login authentication only.",
        provider="offline",
    )
    assert offline_result["analysis_mode"] == "ML + Heuristic Fallback"
    assert offline_result["summary"]
    assert len(offline_result["clauses"]) >= 1

    with patch("permission_engine.llm_analyzer._call_gemini_rest") as mock_gemini:
        mock_gemini.return_value = {
            "summary": "Only essential login cookies are used.",
            "data_collected": ["Email", "Session cookie"],
            "third_party_sharing": ["None"],
            "user_rights": ["One-click withdrawal"],
            "recommended_action": "Safe to Accept",
        }
        gemini_result = analyze_policy_hybrid(
            policy_title="Gemini Policy",
            policy_text="We use strictly necessary session cookies for login authentication only.",
            provider="gemini",
            api_key="AIzaMockedKeyForPytest",
        )

    assert gemini_result["analysis_mode"] == "Hybrid ML + Gemini LLM"
    assert gemini_result["recommended_action"] == "Safe to Accept"

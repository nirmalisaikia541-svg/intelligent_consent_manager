"""Unit and integration tests for Permission Engine and AI/ML + LLM Analyzer (SRS FR-09)."""

from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from audit.models import AuditLog
from consent.models import ConsentPurpose, PolicyAnalysis
from consent.services import deny_consent, grant_consent, withdraw_consent
from permission_engine.engine import verify_permission
from permission_engine.llm_analyzer import analyze_policy_hybrid
from permission_engine.ml_analyzer import analyze_policy_ml, detect_dark_patterns


class PermissionAndMLTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="ml_user",
            email="ml@example.com",
            password="StrongPassword!123",
            role=User.Role.USER,
        )
        self.purpose = ConsentPurpose.objects.create(
            code="personalized_marketing",
            title="Personalized Marketing",
            description="Tailored offers",
            risk_level=ConsentPurpose.RiskLevel.MEDIUM,
        )

    def test_permission_denied_when_not_decided_or_withdrawn(self):
        d1 = verify_permission(user=self.user, purpose_code="personalized_marketing")
        self.assertFalse(d1.allowed)
        self.assertEqual(d1.consent_status, "NOT_DECIDED")

        grant_consent(self.user, self.purpose)
        d2 = verify_permission(
            user=self.user,
            purpose_code="personalized_marketing",
            request_context="Send monthly email newsletter.",
        )
        self.assertTrue(d2.allowed)
        self.assertEqual(d2.consent_status, "GRANTED")

        withdraw_consent(self.user, self.purpose)
        d3 = verify_permission(user=self.user, purpose_code="personalized_marketing")
        self.assertFalse(d3.allowed)
        self.assertEqual(d3.consent_status, "WITHDRAWN")

        deny_consent(self.user, self.purpose)
        d4 = verify_permission(user=self.user, purpose_code="personalized_marketing")
        self.assertFalse(d4.allowed)
        self.assertEqual(d4.consent_status, "DENIED")
        self.assertEqual(AuditLog.objects.filter(action="PERMISSION_CHECK").count(), 4)

    def test_ml_classifier_scores_high_risk_above_low_risk(self):
        low_report = analyze_policy_ml(
            "Privacy-First",
            "We collect only your email for login and never sell or share your personal data with third parties. "
            "You can withdraw consent or delete your account anytime.",
        )
        high_report = analyze_policy_ml(
            "AdBroker Banner",
            "Marketing checkboxes are pre-selected by default. We sell your behavioral profile to third-party data brokers. "
            "No thanks, I hate saving money and prefer paying full price.",
        )
        self.assertGreater(high_report["overall_risk_score"], low_report["overall_risk_score"])
        self.assertGreaterEqual(len(high_report["dark_patterns"]), 2)

    def test_dark_pattern_detector_identifies_confirmshaming(self):
        findings = detect_dark_patterns("No thanks, I hate saving money and prefer paying full price.")
        names = [f.pattern_name for f in findings]
        self.assertIn("Confirmshaming", names)

    def test_hybrid_analyzer_offline_fallback(self):
        result = analyze_policy_hybrid(
            policy_title="Offline Test Policy",
            policy_text="We use strictly necessary session cookies for login security and allow one-click withdrawal.",
            provider="offline",
        )
        self.assertEqual(result["analysis_mode"], "ML + Heuristic Fallback")
        self.assertIn("summary", result)
        self.assertTrue(len(result["clauses"]) >= 1)

    @patch("permission_engine.llm_analyzer._call_gemini_rest")
    def test_hybrid_analyzer_uses_gemini_when_available(self, mock_gemini):
        mock_gemini.return_value = {
            "summary": "Plain-English summary from Gemini.",
            "data_collected": ["Email address"],
            "third_party_sharing": ["None"],
            "user_rights": ["Can withdraw anytime"],
            "recommended_action": "Safe to Accept",
        }
        result = analyze_policy_hybrid(
            policy_title="Mocked Gemini Policy",
            policy_text="We collect only email to authenticate your session.",
            provider="gemini",
            api_key="AIzaFakeKeyForTest",
        )
        self.assertEqual(result["analysis_mode"], "Hybrid ML + Gemini LLM")
        self.assertEqual(result["summary"], "Plain-English summary from Gemini.")

    def test_policy_analyzer_view_persists_analysis(self):
        self.client.force_login(self.user)
        resp = self.client.post(
            reverse("permission_engine:analyzer"),
            {
                "policy_title": "Demo Banner",
                "provider": "offline",
                "policy_text": "We share your browsing profile with third-party data brokers and retain data indefinitely.",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(PolicyAnalysis.objects.filter(user=self.user).count(), 1)

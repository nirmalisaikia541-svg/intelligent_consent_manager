"""Unit, integration, and isolation tests for Consent Module (SRS FR-04 to FR-08, Sec 7)."""

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from audit.models import AuditLog
from consent.models import ConsentHistory, ConsentPurpose, ConsentRecord
from consent.services import deny_consent, grant_consent, withdraw_consent


class ConsentModuleTests(TestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(
            username="user_a",
            email="a@example.com",
            password="StrongPassword!123",
            role=User.Role.USER,
        )
        self.user_b = User.objects.create_user(
            username="user_b",
            email="b@example.com",
            password="StrongPassword!123",
            role=User.Role.USER,
        )
        self.purpose = ConsentPurpose.objects.create(
            code="analytics",
            title="Service Analytics",
            description="Analyze page performance.",
            risk_level=ConsentPurpose.RiskLevel.MEDIUM,
        )

    def test_grant_and_withdraw_consent_lifecycle(self):
        rec = grant_consent(self.user_a, self.purpose, reason="Initial accept")
        self.assertEqual(rec.status, ConsentRecord.Status.GRANTED)
        self.assertIsNotNone(rec.decided_at)
        self.assertIsNone(rec.withdrawn_at)

        rec = withdraw_consent(self.user_a, self.purpose, reason="No longer needed")
        self.assertEqual(rec.status, ConsentRecord.Status.WITHDRAWN)
        self.assertIsNotNone(rec.withdrawn_at)
        self.assertEqual(ConsentHistory.objects.filter(user=self.user_a, purpose=self.purpose).count(), 2)
        self.assertTrue(AuditLog.objects.filter(action="CONSENT_WITHDRAWN", target_user=self.user_a).exists())

    def test_cannot_withdraw_without_prior_grant(self):
        deny_consent(self.user_a, self.purpose, reason="Opt out")
        with self.assertRaises(ValueError):
            withdraw_consent(self.user_a, self.purpose)

    def test_integration_user_to_consent_view_to_database(self):
        self.client.force_login(self.user_a)
        resp = self.client.post(
            reverse("consent:action", args=[self.purpose.id]),
            {"action": "GRANT", "reason": "Accepted in UI"},
        )
        self.assertRedirects(resp, reverse("consent:dashboard"))
        rec = ConsentRecord.objects.get(user=self.user_a, purpose=self.purpose)
        self.assertEqual(rec.status, ConsentRecord.Status.GRANTED)

    def test_security_user_cannot_see_another_users_history(self):
        grant_consent(self.user_b, self.purpose, reason="Secret user B note")
        self.client.force_login(self.user_a)
        resp = self.client.get(reverse("consent:history"))
        self.assertEqual(resp.status_code, 200)
        self.assertNotContains(resp, "Secret user B note")

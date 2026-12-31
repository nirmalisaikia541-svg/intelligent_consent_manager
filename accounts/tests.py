"""Unit and security tests for Authentication Module (SRS FR-01, FR-02, FR-03, Sec 7)."""

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from audit.models import AuditLog


class AuthenticationAndRBACTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="alice",
            email="alice@example.com",
            password="StrongPassword!123",
            role=User.Role.USER,
        )
        self.admin = User.objects.create_user(
            username="admin_user",
            email="admin@example.com",
            password="AdminPassword!123",
            role=User.Role.ADMIN,
        )

    def test_user_registration_validates_and_enforces_user_role(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "bob",
                "email": "bob@example.com",
                "first_name": "Bob",
                "last_name": "Tester",
                "organization": "CS Dept",
                "password1": "ComplexPass!99",
                "password2": "ComplexPass!99",
                "role": "ADMIN",  # Privilege escalation attempt should be ignored
            },
        )
        self.assertRedirects(response, reverse("consent:dashboard"))
        created = User.objects.get(username="bob")
        self.assertEqual(created.role, User.Role.USER)
        self.assertTrue(AuditLog.objects.filter(action="USER_REGISTERED", actor=created).exists())

    def test_invalid_login_logs_failed_attempt(self):
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "alice", "password": "wrong-password"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(AuditLog.objects.filter(action="FAILED_LOGIN", status=AuditLog.Status.FAILED).exists())

    def test_security_regular_user_blocked_from_admin_panel(self):
        self.client.force_login(self.user)
        for url_name in ("admin_panel:dashboard", "admin_panel:purposes", "admin_panel:records", "admin_panel:audit_logs"):
            resp = self.client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 403)
        self.assertTrue(
            AuditLog.objects.filter(
                action="UNAUTHORIZED_ACCESS_ATTEMPT",
                actor=self.user,
                status=AuditLog.Status.DENIED,
            ).exists()
        )

    def test_admin_can_access_admin_dashboard(self):
        self.client.force_login(self.admin)
        resp = self.client.get(reverse("admin_panel:dashboard"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Administrator Dashboard")

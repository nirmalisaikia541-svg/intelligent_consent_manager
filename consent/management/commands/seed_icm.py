"""Seed initial consent purposes and demo accounts for quick testing and viva."""

from django.core.management.base import BaseCommand

from accounts.models import User
from consent.models import ConsentPurpose


DEFAULT_PURPOSES = [
    {
        "code": "essential_auth",
        "title": "Essential Account & Security",
        "description": "Process login credentials, session tokens, and security checks required to keep your account safe.",
        "data_category": "Account & Authentication Data",
        "retention_period": "While account is active",
        "risk_level": ConsentPurpose.RiskLevel.LOW,
        "is_mandatory": True,
    },
    {
        "code": "service_analytics",
        "title": "Product Performance Analytics",
        "description": "Collect aggregated page-load diagnostics and feature usage metrics to improve application reliability.",
        "data_category": "Usage & Telemetry Data",
        "retention_period": "12 months",
        "risk_level": ConsentPurpose.RiskLevel.MEDIUM,
        "is_mandatory": False,
    },
    {
        "code": "personalized_marketing",
        "title": "Personalized Marketing & Offers",
        "description": "Use browsing preferences and activity profile to send tailored promotional emails and recommendations.",
        "data_category": "Behavioral & Contact Data",
        "retention_period": "24 months",
        "risk_level": ConsentPurpose.RiskLevel.MEDIUM,
        "is_mandatory": False,
    },
    {
        "code": "third_party_sharing",
        "title": "Third-Party Partner Data Sharing",
        "description": "Share user identifiers and interest segments with external advertising and analytics partner networks.",
        "data_category": "Identifiers & Cross-App Profile",
        "retention_period": "36 months",
        "risk_level": ConsentPurpose.RiskLevel.HIGH,
        "is_mandatory": False,
    },
    {
        "code": "ai_model_training",
        "title": "AI / ML Model Training",
        "description": "Use anonymized interaction logs and feedback to train and evaluate machine learning models.",
        "data_category": "Interaction Logs & Feedback",
        "retention_period": "18 months",
        "risk_level": ConsentPurpose.RiskLevel.HIGH,
        "is_mandatory": False,
    },
]


class Command(BaseCommand):
    help = "Seed default Consent Purposes and demo USER/ADMIN accounts."

    def handle(self, *args, **options):
        created_purposes = 0
        for item in DEFAULT_PURPOSES:
            _, created = ConsentPurpose.objects.get_or_create(
                code=item["code"],
                defaults=item,
            )
            if created:
                created_purposes += 1

        if not User.objects.filter(username="admin").exists():
            User.objects.create_superuser(
                username="admin",
                email="admin@icm.local",
                password="Admin@12345",
                role=User.Role.ADMIN,
                organization="ICM Governance Team",
            )
            self.stdout.write(self.style.SUCCESS("Created demo ADMIN account: admin / Admin@12345"))

        if not User.objects.filter(username="demo_user").exists():
            User.objects.create_user(
                username="demo_user",
                email="user@icm.local",
                password="User@12345",
                role=User.Role.USER,
                organization="Demo University",
            )
            self.stdout.write(self.style.SUCCESS("Created demo USER account: demo_user / User@12345"))

        self.stdout.write(
            self.style.SUCCESS(f"Seeding complete ({created_purposes} new consent purposes added).")
        )

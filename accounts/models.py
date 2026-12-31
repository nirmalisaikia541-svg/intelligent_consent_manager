"""Custom user model with Role-Based Access Control (SRS FR-01, FR-02, FR-03)."""

from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Application user supporting USER and ADMIN roles."""

    class Role(models.TextChoices):
        USER = "USER", "User"
        ADMIN = "ADMIN", "Administrator"

    role = models.CharField(
        max_length=16,
        choices=Role.choices,
        default=Role.USER,
    )
    organization = models.CharField(max_length=120, blank=True, default="")

    @property
    def is_admin_role(self) -> bool:
        """Return True if the user holds the ADMIN role or superuser privileges."""
        return self.role == self.Role.ADMIN or self.is_superuser

    def __str__(self) -> str:
        return f"{self.username} ({self.role})"

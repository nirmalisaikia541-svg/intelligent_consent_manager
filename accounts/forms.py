"""Registration and login forms with input validation (SRS FR-01, FR-02, NFR 4.1)."""

from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from .models import User


class UserRegistrationForm(UserCreationForm):
    """Validated registration form; always assigns USER role to prevent privilege escalation."""

    email = forms.EmailField(required=True, help_text="Required for account recovery and notifications.")
    first_name = forms.CharField(max_length=80, required=False)
    last_name = forms.CharField(max_length=80, required=False)
    organization = forms.CharField(max_length=120, required=False)

    class Meta:
        model = User
        fields = ("username", "email", "first_name", "last_name", "organization")

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email address already exists.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.role = User.Role.USER
        if commit:
            user.save()
        return user


class UserLoginForm(AuthenticationForm):
    """Styled login form for registered users and administrators."""

    username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={"autocomplete": "username", "placeholder": "Enter username"}),
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password", "placeholder": "Enter password"}),
    )

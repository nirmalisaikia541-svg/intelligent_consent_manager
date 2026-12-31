"""Forms for administrator management of consent purposes (SRS Objective 8)."""

from django import forms

from consent.models import ConsentPurpose


class ConsentPurposeForm(forms.ModelForm):
    class Meta:
        model = ConsentPurpose
        fields = (
            "code",
            "title",
            "description",
            "data_category",
            "retention_period",
            "risk_level",
            "is_mandatory",
            "is_active",
        )
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
        }

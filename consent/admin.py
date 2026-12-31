from django.contrib import admin

from .models import ConsentHistory, ConsentPurpose, ConsentRecord, PolicyAnalysis


@admin.register(ConsentPurpose)
class ConsentPurposeAdmin(admin.ModelAdmin):
    list_display = ("title", "code", "data_category", "risk_level", "is_active", "is_mandatory")
    list_filter = ("risk_level", "is_active", "is_mandatory")
    search_fields = ("title", "code", "description")


@admin.register(ConsentRecord)
class ConsentRecordAdmin(admin.ModelAdmin):
    list_display = ("user", "purpose", "status", "decided_at", "withdrawn_at")
    list_filter = ("status", "purpose")
    search_fields = ("user__username", "purpose__title", "purpose__code")


@admin.register(ConsentHistory)
class ConsentHistoryAdmin(admin.ModelAdmin):
    list_display = ("user", "purpose", "previous_status", "new_status", "changed_at")
    list_filter = ("new_status", "purpose")


@admin.register(PolicyAnalysis)
class PolicyAnalysisAdmin(admin.ModelAdmin):
    list_display = ("policy_title", "user", "overall_risk_score", "risk_level", "analysis_mode", "created_at")
    list_filter = ("risk_level", "analysis_mode")

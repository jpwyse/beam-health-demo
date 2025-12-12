from django.contrib import admin
from .orm_models import (
    PracticeModel,
    PatientModel,
    ProviderModel,
    InsuranceCoverageModel,
    AppointmentModel,
    LLMCallLog,
)


@admin.register(PracticeModel)
class PracticeAdmin(admin.ModelAdmin):
    list_display = ['name', 'external_id', 'source_system', 'created_at']
    search_fields = ['name', 'external_id']


@admin.register(PatientModel)
class PatientAdmin(admin.ModelAdmin):
    list_display = ['full_name', 'dob', 'email', 'phone', 'external_id', 'practice']
    search_fields = ['first_name', 'last_name', 'email', 'external_id']
    list_filter = ['practice', 'gender']


@admin.register(ProviderModel)
class ProviderAdmin(admin.ModelAdmin):
    list_display = ['full_name', 'specialty', 'external_id']
    search_fields = ['full_name', 'specialty']


@admin.register(InsuranceCoverageModel)
class InsuranceCoverageAdmin(admin.ModelAdmin):
    list_display = ['payer_name', 'plan_name', 'eligible', 'copay_amount', 'patient', 'external_id']
    search_fields = ['payer_name', 'plan_name']
    list_filter = ['eligible', 'payer_name']


@admin.register(AppointmentModel)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ['external_id', 'start', 'status', 'patient', 'slot_duration_minutes']
    search_fields = ['external_id', 'patient__first_name', 'patient__last_name']
    list_filter = ['status', 'start']
    date_hierarchy = 'start'


@admin.register(LLMCallLog)
class LLMCallLogAdmin(admin.ModelAdmin):
    list_display = ['created_at', 'call_type', 'model', 'appointment']
    list_filter = ['call_type', 'model']
    readonly_fields = ['created_at', 'prompt', 'response']

"""
Django admin — Phase 2 extended AcquisitionProject admin.
"""

from django.contrib import admin
from .models import AcquisitionProject


@admin.register(AcquisitionProject)
class AcquisitionProjectAdmin(admin.ModelAdmin):
    list_display = [
        'project_id', 'project_name', 'location', 'project_category',
        'current_stage', 'project_status', 'progress_percentage',
        'data_verification_status', 'acquisition_start_date', 'expected_completion_date',
    ]
    search_fields = ['project_id', 'project_name', 'location']
    list_filter = [
        'project_status', 'current_stage', 'project_category',
        'documentation_status', 'legal_dispute_status',
        'compensation_status', 'approval_status', 'data_verification_status',
    ]
    readonly_fields = ['created_at', 'updated_at']
    fieldsets = [
        ('Project Identification', {
            'fields': ('project_id', 'project_name', 'location', 'project_category'),
        }),
        ('Land Details', {
            'fields': (
                'total_land_area', 'project_budget', 'number_of_land_parcels',
                'number_of_landowners', 'resolved_land_parcels', 'pending_land_parcels',
            ),
        }),
        ('Timeline', {
            'fields': (
                'acquisition_start_date', 'expected_completion_date', 'actual_completion_date',
                'approval_submission_date', 'approval_received_date',
                'environmental_clearance_date',
            ),
        }),
        ('Status & Progress', {
            'fields': ('current_stage', 'project_status', 'progress_percentage'),
        }),
        ('Documentation & Legal', {
            'fields': (
                'documentation_status', 'legal_dispute_status',
                'legal_dispute_count', 'compensation_status',
            ),
        }),
        ('Approvals', {
            'fields': ('approval_status', 'environmental_clearance_status'),
        }),
        ('Data Quality', {
            'fields': ('data_verification_status', 'last_verification_date', 'data_source'),
        }),
        ('System', {
            'classes': ('collapse',),
            'fields': ('created_at', 'updated_at'),
        }),
    ]

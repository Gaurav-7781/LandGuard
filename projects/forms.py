"""
Forms for AcquisitionProject — Phase 2 extended fields.
"""

from django import forms
from .models import AcquisitionProject


class AcquisitionProjectForm(forms.ModelForm):

    DATE_WIDGET = lambda: forms.DateInput(attrs={'class': 'form-control', 'type': 'date'})

    class Meta:
        model = AcquisitionProject
        fields = [
            # Phase 1 fields
            'project_id', 'project_name', 'location', 'project_category',
            'total_land_area', 'project_budget', 'number_of_land_parcels',
            'acquisition_start_date', 'expected_completion_date',
            'current_stage', 'project_status',
            'documentation_status', 'legal_dispute_status',
            'compensation_status', 'approval_status',
            'environmental_clearance_status', 'progress_percentage',
            # Phase 2 fields
            'number_of_landowners', 'resolved_land_parcels', 'pending_land_parcels',
            'legal_dispute_count',
            'actual_completion_date',
            'approval_submission_date', 'approval_received_date',
            'environmental_clearance_date',
            'data_verification_status', 'last_verification_date', 'data_source',
        ]
        widgets = {
            'project_id':                       forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. LG-2024-001'}),
            'project_name':                     forms.TextInput(attrs={'class': 'form-control'}),
            'location':                         forms.TextInput(attrs={'class': 'form-control'}),
            'project_category':                 forms.Select(attrs={'class': 'form-select'}),
            'total_land_area':                  forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'project_budget':                   forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'placeholder': 'Budget in Cr INR'}),
            'number_of_land_parcels':           forms.NumberInput(attrs={'class': 'form-control', 'min': '0'}),
            'number_of_landowners':             forms.NumberInput(attrs={'class': 'form-control', 'min': '0'}),
            'resolved_land_parcels':            forms.NumberInput(attrs={'class': 'form-control', 'min': '0'}),
            'pending_land_parcels':             forms.NumberInput(attrs={'class': 'form-control', 'min': '0'}),
            'legal_dispute_count':              forms.NumberInput(attrs={'class': 'form-control', 'min': '0'}),
            'acquisition_start_date':           forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'expected_completion_date':         forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'actual_completion_date':           forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'approval_submission_date':         forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'approval_received_date':           forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'environmental_clearance_date':     forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'last_verification_date':           forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'current_stage':                    forms.Select(attrs={'class': 'form-select'}),
            'project_status':                   forms.Select(attrs={'class': 'form-select'}),
            'documentation_status':             forms.Select(attrs={'class': 'form-select'}),
            'legal_dispute_status':             forms.Select(attrs={'class': 'form-select'}),
            'compensation_status':              forms.Select(attrs={'class': 'form-select'}),
            'approval_status':                  forms.Select(attrs={'class': 'form-select'}),
            'environmental_clearance_status':   forms.Select(attrs={'class': 'form-select'}),
            'data_verification_status':         forms.Select(attrs={'class': 'form-select'}),
            'progress_percentage':              forms.NumberInput(attrs={'class': 'form-control', 'min': '0', 'max': '100'}),
            'data_source':                      forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Reference or data source'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name in (
            'number_of_landowners',
            'resolved_land_parcels',
            'pending_land_parcels',
            'legal_dispute_count',
            'data_verification_status',
        ):
            if field_name in self.fields:
                self.fields[field_name].required = False

    def clean_number_of_landowners(self):
        return self.cleaned_data.get('number_of_landowners') or 0

    def clean_resolved_land_parcels(self):
        return self.cleaned_data.get('resolved_land_parcels') or 0

    def clean_pending_land_parcels(self):
        return self.cleaned_data.get('pending_land_parcels') or 0

    def clean_legal_dispute_count(self):
        return self.cleaned_data.get('legal_dispute_count') or 0

    def clean_data_verification_status(self):
        return self.cleaned_data.get('data_verification_status') or 'unverified'

    def clean(self):
        cleaned = super().clean()
        start = cleaned.get('acquisition_start_date')
        end = cleaned.get('expected_completion_date')
        if start and end and end < start:
            raise forms.ValidationError(
                'Expected completion date must be after the acquisition start date.'
            )
        return cleaned

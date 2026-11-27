"""
Forms for milestones.
"""

from django import forms
from activity.models import ProjectMilestone


class ProjectMilestoneForm(forms.ModelForm):
    class Meta:
        model = ProjectMilestone
        fields = [
            'title', 'description', 'category',
            'planned_start_date', 'planned_completion_date',
            'actual_completion_date', 'status',
        ]
        widgets = {
            'title':                    forms.TextInput(attrs={'class': 'form-control'}),
            'description':              forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'category':                 forms.Select(attrs={'class': 'form-select'}),
            'planned_start_date':       forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'planned_completion_date':  forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'actual_completion_date':   forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'status':                   forms.Select(attrs={'class': 'form-select'}),
        }

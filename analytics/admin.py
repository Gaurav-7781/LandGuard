"""
Admin registration for the analytics app.
"""

from django.contrib import admin
from .models import RiskPrediction


@admin.register(RiskPrediction)
class RiskPredictionAdmin(admin.ModelAdmin):
    list_display = ['project', 'delay_probability', 'risk_category', 'model_name', 'model_version', 'predicted_by', 'predicted_at']
    list_filter = ['risk_category', 'model_name', 'model_version']
    search_fields = ['project__project_id', 'project__project_name', 'summary']
    readonly_fields = ['predicted_at']

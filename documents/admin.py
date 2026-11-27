"""
Admin registration for the documents app.
"""

from django.contrib import admin
from .models import ProjectDocument


@admin.register(ProjectDocument)
class ProjectDocumentAdmin(admin.ModelAdmin):
    list_display = ['title', 'project', 'category', 'uploaded_by', 'verification_status', 'uploaded_at']
    list_filter = ['category', 'verification_status']
    search_fields = ['title', 'project__project_name', 'project__project_id']
    readonly_fields = ['uploaded_at', 'updated_at', 'uploaded_by']

    def save_model(self, request, obj, form, change):
        if not obj.pk:
            obj.uploaded_by = request.user
        super().save_model(request, obj, form, change)

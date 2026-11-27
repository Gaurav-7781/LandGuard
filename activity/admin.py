"""
Admin registration for activity logs and milestones.
"""

from django.contrib import admin
from .models import ActivityLog, ProjectMilestone


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ['timestamp', 'user', 'project', 'action', 'description']
    list_filter = ['action']
    search_fields = ['description', 'user__username', 'project__project_id']
    readonly_fields = ['timestamp', 'user', 'project', 'action', 'description']

    def has_add_permission(self, request):
        return False


@admin.register(ProjectMilestone)
class ProjectMilestoneAdmin(admin.ModelAdmin):
    list_display = ['title', 'project', 'category', 'status', 'planned_completion_date', 'actual_completion_date']
    list_filter = ['status', 'category']
    search_fields = ['title', 'project__project_id', 'project__project_name']

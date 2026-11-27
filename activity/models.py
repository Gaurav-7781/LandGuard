"""
Models for activity logging and project milestones.
"""

from django.db import models
from django.contrib.auth import get_user_model
from projects.models import AcquisitionProject
from django.utils import timezone

User = get_user_model()


class ActivityLog(models.Model):
    ACTION_CHOICES = [
        ('project_created',      'Project Created'),
        ('project_updated',      'Project Updated'),
        ('project_deleted',      'Project Deleted'),
        ('document_uploaded',    'Document Uploaded'),
        ('document_deleted',     'Document Deleted'),
        ('milestone_created',    'Milestone Created'),
        ('milestone_updated',    'Milestone Updated'),
        ('milestone_completed',  'Milestone Completed'),
        ('milestone_deleted',    'Milestone Deleted'),
        ('data_verified',        'Data Verified'),
        ('risk_predicted',       'Risk Prediction Generated'),
        ('other',                'Other'),
    ]

    user = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='activity_logs',
    )
    project = models.ForeignKey(
        AcquisitionProject, on_delete=models.CASCADE,
        null=True, blank=True, related_name='activity_logs',
    )
    action = models.CharField(max_length=40, choices=ACTION_CHOICES)
    description = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']
        verbose_name = 'Activity Log'
        verbose_name_plural = 'Activity Logs'

    def __str__(self):
        return f'{self.get_action_display()} by {self.user} at {self.timestamp:%Y-%m-%d %H:%M}'


class ProjectMilestone(models.Model):
    CATEGORY_CHOICES = [
        ('survey',          'Land Survey'),
        ('identification',  'Landowner Identification'),
        ('verification',    'Document Verification'),
        ('assessment',      'Compensation Assessment'),
        ('legal',           'Legal Clearance'),
        ('approval',        'Government Approval'),
        ('possession',      'Land Possession'),
        ('other',           'Other'),
    ]

    STATUS_CHOICES = [
        ('pending',      'Pending'),
        ('in_progress',  'In Progress'),
        ('completed',    'Completed'),
        ('delayed',      'Delayed'),
        ('cancelled',    'Cancelled'),
    ]

    project = models.ForeignKey(
        AcquisitionProject, on_delete=models.CASCADE,
        related_name='milestones', verbose_name='Project',
    )
    title = models.CharField(max_length=200, verbose_name='Milestone Title')
    description = models.TextField(blank=True, verbose_name='Description')
    category = models.CharField(
        max_length=30, choices=CATEGORY_CHOICES, default='other',
        verbose_name='Category',
    )
    planned_start_date = models.DateField(
        null=True, blank=True, verbose_name='Planned Start Date',
    )
    planned_completion_date = models.DateField(
        null=True, blank=True, verbose_name='Planned Completion Date',
    )
    actual_completion_date = models.DateField(
        null=True, blank=True, verbose_name='Actual Completion Date',
    )
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default='pending',
        verbose_name='Status',
    )
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='created_milestones', verbose_name='Created By',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['planned_start_date', 'planned_completion_date', 'created_at']
        verbose_name = 'Project Milestone'
        verbose_name_plural = 'Project Milestones'

    def __str__(self):
        return f'{self.title} ({self.project.project_id})'

    def is_overdue(self):
        from datetime import date
        if self.status in ('completed', 'cancelled'):
            return False
        if self.planned_completion_date:
            due = self.planned_completion_date
            if isinstance(due, str):
                due = date.fromisoformat(due)
            return timezone.now().date() > due
        return False

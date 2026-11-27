"""
Models for the documents app.
"""

import os
from django.db import models
from django.contrib.auth import get_user_model
from django.conf import settings
from projects.models import AcquisitionProject

User = get_user_model()


def document_upload_path(instance, filename):
    """Store files under media/documents/project_<id>/filename."""
    ext = filename.rsplit('.', 1)[-1].lower()
    safe_name = filename.replace(' ', '_')
    return f'documents/project_{instance.project.project_id}/{safe_name}'


class ProjectDocument(models.Model):
    CATEGORY_CHOICES = [
        ('land_ownership',      'Land Ownership Records'),
        ('acquisition_notice',  'Acquisition Notices'),
        ('compensation',        'Compensation Documents'),
        ('legal',               'Legal Documents'),
        ('govt_approval',       'Government Approvals'),
        ('env_clearance',       'Environmental Clearances'),
        ('survey_report',       'Survey Reports'),
        ('other',               'Other'),
    ]

    VERIFICATION_CHOICES = [
        ('pending',   'Pending Review'),
        ('verified',  'Verified'),
        ('rejected',  'Rejected'),
    ]

    project = models.ForeignKey(
        AcquisitionProject, on_delete=models.CASCADE,
        related_name='documents', verbose_name='Project',
    )
    title = models.CharField(max_length=200, verbose_name='Document Title')
    category = models.CharField(
        max_length=30, choices=CATEGORY_CHOICES, default='other',
        verbose_name='Category',
    )
    file = models.FileField(upload_to=document_upload_path, verbose_name='File')
    description = models.TextField(blank=True, verbose_name='Description')
    uploaded_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True,
        related_name='uploaded_documents', verbose_name='Uploaded By',
    )
    verification_status = models.CharField(
        max_length=20, choices=VERIFICATION_CHOICES, default='pending',
        verbose_name='Verification Status',
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-uploaded_at']
        verbose_name = 'Project Document'
        verbose_name_plural = 'Project Documents'

    def __str__(self):
        return f'{self.title} [{self.get_category_display()}]'

    def filename(self):
        return os.path.basename(self.file.name)

    def file_extension(self):
        name = self.filename()
        if '.' in name:
            return name.rsplit('.', 1)[-1].upper()
        return ''

    def file_size_kb(self):
        try:
            return round(self.file.size / 1024, 1)
        except Exception:
            return 0

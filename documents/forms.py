"""
Forms for the documents app.
"""

import os
from django import forms
from django.conf import settings
from .models import ProjectDocument


ALLOWED_EXT = getattr(
    settings, 'DOCUMENT_ALLOWED_EXTENSIONS',
    ['pdf', 'doc', 'docx', 'xls', 'xlsx', 'jpg', 'jpeg', 'png', 'txt', 'csv', 'zip']
)
MAX_MB = getattr(settings, 'DOCUMENT_MAX_SIZE_MB', 20)
DANGEROUS_MIME_PREFIXES = ['application/x-msdownload', 'application/x-executable']


class ProjectDocumentForm(forms.ModelForm):
    class Meta:
        model = ProjectDocument
        fields = ['project', 'title', 'category', 'file', 'description', 'verification_status']
        widgets = {
            'project':              forms.Select(attrs={'class': 'form-select'}),
            'title':                forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Document title'}),
            'category':             forms.Select(attrs={'class': 'form-select'}),
            'file':                 forms.FileInput(attrs={'class': 'form-control'}),
            'description':          forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Optional description'}),
            'verification_status':  forms.Select(attrs={'class': 'form-select'}),
        }

    def clean_file(self):
        f = self.cleaned_data.get('file')
        if not f:
            return f

        # Extension check
        name = f.name
        if '.' not in name:
            raise forms.ValidationError('File must have an extension.')
        ext = name.rsplit('.', 1)[-1].lower()
        if ext not in ALLOWED_EXT:
            raise forms.ValidationError(
                f'File type ".{ext}" is not allowed. Allowed: {", ".join(ALLOWED_EXT)}'
            )

        # Size check
        max_bytes = MAX_MB * 1024 * 1024
        if f.size > max_bytes:
            raise forms.ValidationError(
                f'File size ({f.size // (1024*1024)} MB) exceeds limit of {MAX_MB} MB.'
            )

        # Reject executables by name pattern
        dangerous_exts = ['exe', 'bat', 'sh', 'cmd', 'msi', 'vbs', 'js', 'jar', 'ps1', 'php', 'py']
        if ext in dangerous_exts:
            raise forms.ValidationError(f'Executable files (.{ext}) are not allowed.')

        content_type = getattr(f, 'content_type', '') or ''
        if any(content_type.startswith(prefix) for prefix in DANGEROUS_MIME_PREFIXES + ['application/x-dosexec']):
            raise forms.ValidationError('Executable MIME types are not allowed.')

        return f

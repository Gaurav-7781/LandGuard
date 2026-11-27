"""
Views for the documents app.
"""

import os
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib import messages
from django.db.models import Q
from django.http import FileResponse, Http404

from projects.models import AcquisitionProject
from activity.utils import log_action
from .models import ProjectDocument
from .forms import ProjectDocumentForm


def _can_manage(user):
    """True if user is admin or project officer."""
    return user.is_superuser or user.groups.filter(name__in=['Administrator', 'Project Officer']).exists()


@login_required
def document_list(request):
    """List all documents across projects with search and filter."""
    qs = ProjectDocument.objects.select_related('project', 'uploaded_by').all()

    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(project__project_name__icontains=q))

    cat = request.GET.get('category', '')
    if cat:
        qs = qs.filter(category=cat)

    proj_id = request.GET.get('project', '')
    if proj_id:
        qs = qs.filter(project__pk=proj_id)

    context = {
        'documents': qs,
        'query': q,
        'category_filter': cat,
        'project_filter': proj_id,
        'category_choices': ProjectDocument.CATEGORY_CHOICES,
        'projects': AcquisitionProject.objects.order_by('project_name'),
        'total_count': qs.count(),
    }
    return render(request, 'documents/list.html', context)


@login_required
def document_detail(request, pk):
    doc = get_object_or_404(ProjectDocument, pk=pk)
    return render(request, 'documents/detail.html', {'doc': doc})


@login_required
def document_upload(request, project_pk=None):
    """Upload a document, optionally pre-linked to a project."""
    if not _can_manage(request.user):
        messages.error(request, 'You do not have permission to upload documents.')
        return redirect('documents:list')

    initial = {}
    if project_pk:
        project = get_object_or_404(AcquisitionProject, pk=project_pk)
        initial['project'] = project

    if request.method == 'POST':
        form = ProjectDocumentForm(request.POST, request.FILES)
        if form.is_valid():
            doc = form.save(commit=False)
            doc.uploaded_by = request.user
            doc.save()
            log_action(
                request.user, doc.project, 'document_uploaded',
                f'Uploaded document "{doc.title}" [{doc.get_category_display()}]',
            )
            messages.success(request, f'Document "{doc.title}" uploaded successfully.')
            return redirect('projects:detail', pk=doc.project.pk)
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = ProjectDocumentForm(initial=initial)

    return render(request, 'documents/upload.html', {
        'form': form,
        'project_pk': project_pk,
    })


@login_required
def document_download(request, pk):
    """Serve the document file — requires login."""
    doc = get_object_or_404(ProjectDocument, pk=pk)
    try:
        return FileResponse(doc.file.open('rb'), as_attachment=True, filename=doc.filename())
    except FileNotFoundError:
        raise Http404('File not found on server.')


@login_required
def document_delete(request, pk):
    """Delete document with confirmation."""
    doc = get_object_or_404(ProjectDocument, pk=pk)
    if not _can_manage(request.user):
        messages.error(request, 'You do not have permission to delete documents.')
        return redirect('documents:detail', pk=pk)

    project = doc.project
    if request.method == 'POST':
        title = doc.title
        try:
            doc.file.delete(save=False)
        except Exception:
            pass
        doc.delete()
        log_action(request.user, project, 'document_deleted', f'Deleted document "{title}"')
        messages.success(request, f'Document "{title}" deleted.')
        return redirect('projects:detail', pk=project.pk)

    return render(request, 'documents/confirm_delete.html', {'doc': doc})

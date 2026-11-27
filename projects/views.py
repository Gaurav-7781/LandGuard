"""
Views for the projects app — Phase 2 enhanced with RBAC, pagination, sorting, activity logging.
"""

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q
from django.core.paginator import Paginator

from .models import AcquisitionProject
from .forms import AcquisitionProjectForm
from activity.utils import log_action


def _can_manage(user):
    """True if user has edit rights (admin or project officer)."""
    return user.is_superuser or user.groups.filter(
        name__in=['Administrator', 'Project Officer']
    ).exists()


@login_required
def project_list(request):
    """Display all projects with search, filter, sort, and pagination."""
    qs = AcquisitionProject.objects.all()

    # ── Search ─────────────────────────────────────────────────────────────────
    query = request.GET.get('q', '').strip()
    if query:
        qs = qs.filter(
            Q(project_id__icontains=query)
            | Q(project_name__icontains=query)
            | Q(location__icontains=query)
        )

    # ── Filters ────────────────────────────────────────────────────────────────
    status_filter = request.GET.get('status', '')
    if status_filter:
        qs = qs.filter(project_status=status_filter)

    stage_filter = request.GET.get('stage', '')
    if stage_filter:
        qs = qs.filter(current_stage=stage_filter)

    location_filter = request.GET.get('location', '').strip()
    if location_filter:
        qs = qs.filter(location__icontains=location_filter)

    category_filter = request.GET.get('category', '')
    if category_filter:
        qs = qs.filter(project_category=category_filter)

    # ── Sorting ────────────────────────────────────────────────────────────────
    sort = request.GET.get('sort', '-created_at')
    allowed_sorts = {
        'project_id', '-project_id',
        'project_name', '-project_name',
        'acquisition_start_date', '-acquisition_start_date',
        'progress_percentage', '-progress_percentage',
        'created_at', '-created_at',
    }
    if sort not in allowed_sorts:
        sort = '-created_at'
    qs = qs.order_by(sort)

    total_count = qs.count()

    # ── Pagination ─────────────────────────────────────────────────────────────
    paginator = Paginator(qs, 15)
    page_num = request.GET.get('page', 1)
    try:
        page_obj = paginator.get_page(page_num)
    except Exception:
        page_obj = paginator.get_page(1)

    context = {
        'page_obj': page_obj,
        'projects': page_obj,
        'query': query,
        'status_filter': status_filter,
        'stage_filter': stage_filter,
        'location_filter': location_filter,
        'category_filter': category_filter,
        'sort': sort,
        'status_choices': AcquisitionProject.STATUS_CHOICES,
        'stage_choices': AcquisitionProject.STAGE_CHOICES,
        'category_choices': AcquisitionProject.CATEGORY_CHOICES,
        'total_count': total_count,
        'can_manage': _can_manage(request.user),
    }
    return render(request, 'projects/list.html', context)


@login_required
def project_detail(request, pk):
    """Full project detail — overview, documents, milestones, activity, predictive analytics."""
    import json
    from activity.models import ActivityLog, ProjectMilestone
    from documents.models import ProjectDocument
    from analytics.services import get_model_metadata

    project = get_object_or_404(AcquisitionProject, pk=pk)
    milestones = project.milestones.all()
    documents = project.documents.select_related('uploaded_by').all()
    activity_logs = project.activity_logs.select_related('user').all()[:20]
    overdue_milestones = [m for m in milestones if m.is_overdue()]

    prediction_history = project.risk_predictions.select_related('predicted_by').all()[:5]
    latest_prediction = prediction_history[0] if prediction_history else None
    model_metadata = get_model_metadata()

    fi_items = []
    if latest_prediction and latest_prediction.feature_importance:
        fi_items = latest_prediction.feature_importance[:6]
    elif model_metadata and model_metadata.get('feature_importance'):
        fi_items = model_metadata['feature_importance'][:6]

    fi_labels_json = json.dumps([item['label'] for item in fi_items])
    fi_values_json = json.dumps([item['importance'] for item in fi_items])

    context = {
        'project': project,
        'milestones': milestones,
        'overdue_milestones': overdue_milestones,
        'documents': documents,
        'activity_logs': activity_logs,
        'can_manage': _can_manage(request.user),
        'latest_prediction': latest_prediction,
        'prediction_history': prediction_history,
        'model_metadata': model_metadata,
        'fi_labels_json': fi_labels_json,
        'fi_values_json': fi_values_json,
    }
    return render(request, 'projects/detail.html', context)


@login_required
def project_add(request):
    """Create a new acquisition project."""
    if not _can_manage(request.user):
        messages.error(request, 'You do not have permission to add projects.')
        return redirect('projects:list')

    if request.method == 'POST':
        form = AcquisitionProjectForm(request.POST)
        if form.is_valid():
            project = form.save()
            log_action(
                request.user, project, 'project_created',
                f'Created project "{project.project_name}" [{project.project_id}]',
            )
            messages.success(request, f'Project "{project.project_name}" added successfully.')
            return redirect('projects:detail', pk=project.pk)
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = AcquisitionProjectForm()

    return render(request, 'projects/form.html', {
        'form': form,
        'form_title': 'Add New Project',
        'submit_label': 'Add Project',
    })


@login_required
def project_edit(request, pk):
    """Edit an existing acquisition project."""
    project = get_object_or_404(AcquisitionProject, pk=pk)
    if not _can_manage(request.user):
        messages.error(request, 'You do not have permission to edit projects.')
        return redirect('projects:detail', pk=pk)

    if request.method == 'POST':
        form = AcquisitionProjectForm(request.POST, instance=project)
        if form.is_valid():
            form.save()
            log_action(
                request.user, project, 'project_updated',
                f'Updated project "{project.project_name}"',
            )
            messages.success(request, f'Project "{project.project_name}" updated successfully.')
            return redirect('projects:detail', pk=pk)
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = AcquisitionProjectForm(instance=project)

    return render(request, 'projects/form.html', {
        'form': form,
        'form_title': f'Edit Project — {project.project_id}',
        'submit_label': 'Save Changes',
        'project': project,
    })


@login_required
def project_delete(request, pk):
    """Delete a project after confirmation. Admin only."""
    project = get_object_or_404(AcquisitionProject, pk=pk)
    if not (request.user.is_superuser or request.user.groups.filter(name='Administrator').exists()):
        messages.error(request, 'Only administrators can delete projects.')
        return redirect('projects:detail', pk=pk)

    if request.method == 'POST':
        name = project.project_name
        log_action(request.user, None, 'project_deleted', f'Deleted project "{name}" [{project.project_id}]')
        project.delete()
        messages.success(request, f'Project "{name}" deleted.')
        return redirect('projects:list')

    return render(request, 'projects/confirm_delete.html', {'project': project})

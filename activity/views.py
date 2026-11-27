"""
Views for activity logs and project milestones.
"""

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone

from projects.models import AcquisitionProject
from activity.utils import log_action
from .models import ActivityLog, ProjectMilestone
from .forms import ProjectMilestoneForm


def _can_manage(user):
    return user.is_superuser or user.groups.filter(name__in=['Administrator', 'Project Officer']).exists()


@login_required
def activity_feed(request):
    """Global activity feed."""
    logs = ActivityLog.objects.select_related('user', 'project').all()[:100]
    return render(request, 'activity/feed.html', {'logs': logs})


# ── Milestone views ────────────────────────────────────────────────────────────

@login_required
def milestone_add(request, project_pk):
    project = get_object_or_404(AcquisitionProject, pk=project_pk)
    if not _can_manage(request.user):
        messages.error(request, 'You do not have permission to add milestones.')
        return redirect('projects:detail', pk=project_pk)

    if request.method == 'POST':
        form = ProjectMilestoneForm(request.POST)
        if form.is_valid():
            ms = form.save(commit=False)
            ms.project = project
            ms.created_by = request.user
            ms.save()
            log_action(
                request.user, project, 'milestone_created',
                f'Added milestone "{ms.title}"',
            )
            messages.success(request, f'Milestone "{ms.title}" added.')
            return redirect('projects:detail', pk=project_pk)
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = ProjectMilestoneForm()

    return render(request, 'activity/milestone_form.html', {
        'form': form,
        'project': project,
        'form_title': 'Add Milestone',
        'submit_label': 'Add Milestone',
    })


@login_required
def milestone_edit(request, pk):
    ms = get_object_or_404(ProjectMilestone, pk=pk)
    if not _can_manage(request.user):
        messages.error(request, 'You do not have permission to edit milestones.')
        return redirect('projects:detail', pk=ms.project.pk)

    if request.method == 'POST':
        form = ProjectMilestoneForm(request.POST, instance=ms)
        if form.is_valid():
            form.save()
            log_action(
                request.user, ms.project, 'milestone_updated',
                f'Updated milestone "{ms.title}"',
            )
            messages.success(request, f'Milestone "{ms.title}" updated.')
            return redirect('projects:detail', pk=ms.project.pk)
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = ProjectMilestoneForm(instance=ms)

    return render(request, 'activity/milestone_form.html', {
        'form': form,
        'project': ms.project,
        'milestone': ms,
        'form_title': f'Edit Milestone — {ms.title}',
        'submit_label': 'Save Changes',
    })


@login_required
def milestone_complete(request, pk):
    """Mark a milestone as completed via POST."""
    ms = get_object_or_404(ProjectMilestone, pk=pk)
    if not _can_manage(request.user):
        messages.error(request, 'You do not have permission to complete milestones.')
        return redirect('projects:detail', pk=ms.project.pk)

    if request.method == 'POST':
        ms.status = 'completed'
        ms.actual_completion_date = timezone.now().date()
        ms.save()
        log_action(
            request.user, ms.project, 'milestone_completed',
            f'Marked milestone "{ms.title}" as completed',
        )
        messages.success(request, f'Milestone "{ms.title}" marked as completed.')
    return redirect('projects:detail', pk=ms.project.pk)


@login_required
def milestone_delete(request, pk):
    ms = get_object_or_404(ProjectMilestone, pk=pk)
    if not _can_manage(request.user):
        messages.error(request, 'You do not have permission to delete milestones.')
        return redirect('projects:detail', pk=ms.project.pk)

    project = ms.project
    if request.method == 'POST':
        title = ms.title
        ms.delete()
        log_action(request.user, project, 'milestone_deleted', f'Deleted milestone "{title}"')
        messages.success(request, f'Milestone "{title}" deleted.')
        return redirect('projects:detail', pk=project.pk)

    return render(request, 'activity/milestone_confirm_delete.html', {
        'milestone': ms, 'project': project,
    })

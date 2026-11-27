"""
Views for LandGuard Phase 3 — Predictive Risk Analytics.
"""

import json
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from projects.models import AcquisitionProject
from .models import RiskPrediction
from .services import get_model_metadata, predict_and_save_project


def _can_predict(user):
    """True if user is Administrator or Project Officer."""
    return user.is_superuser or user.groups.filter(
        name__in=['Administrator', 'Project Officer']
    ).exists()


@login_required
def risk_dashboard(request):
    """Dedicated Risk Analytics page with summary cards, Chart.js distribution, filters, and high-risk table."""
    status_filter = request.GET.get('status', '').strip()
    location_filter = request.GET.get('location', '').strip()
    risk_filter = request.GET.get('risk', '').strip()

    projects_qs = AcquisitionProject.objects.all()
    if status_filter:
        projects_qs = projects_qs.filter(project_status=status_filter)
    if location_filter:
        projects_qs = projects_qs.filter(location__icontains=location_filter)

    # Fetch latest prediction per project
    all_preds = RiskPrediction.objects.select_related('project').order_by('project_id', '-predicted_at')
    latest_by_project = {}
    for pred in all_preds:
        if pred.project_id not in latest_by_project:
            latest_by_project[pred.project_id] = pred

    rows = []
    risk_counts = {'low': 0, 'medium': 0, 'high': 0, 'unassessed': 0}

    for proj in projects_qs:
        pred = latest_by_project.get(proj.id)
        cat = pred.risk_category if pred else 'unassessed'
        risk_counts[cat] = risk_counts.get(cat, 0) + 1
        if risk_filter and cat != risk_filter:
            continue
        rows.append({'project': proj, 'prediction': pred})

    # Sort rows: high risk first, then medium, low, unassessed
    order_map = {'high': 0, 'medium': 1, 'low': 2, 'unassessed': 3}
    rows.sort(
        key=lambda r: (
            order_map.get(r['prediction'].risk_category if r['prediction'] else 'unassessed', 3),
            -(r['prediction'].delay_probability if r['prediction'] else -1),
        )
    )

    high_risk_rows = [
        r for r in rows if r['prediction'] and r['prediction'].risk_category == 'high'
    ]

    model_metadata = get_model_metadata()

    chart_labels = ['Low Risk', 'Medium Risk', 'High Risk', 'Not Assessed']
    chart_counts = [
        risk_counts['low'],
        risk_counts['medium'],
        risk_counts['high'],
        risk_counts['unassessed'],
    ]

    context = {
        'rows': rows,
        'high_risk_rows': high_risk_rows,
        'low_count': risk_counts['low'],
        'medium_count': risk_counts['medium'],
        'high_count': risk_counts['high'],
        'unassessed_count': risk_counts['unassessed'],
        'total_projects': projects_qs.count(),
        'status_filter': status_filter,
        'location_filter': location_filter,
        'risk_filter': risk_filter,
        'status_choices': AcquisitionProject.STATUS_CHOICES,
        'risk_choices': RiskPrediction.RISK_CATEGORY_CHOICES,
        'chart_labels_json': json.dumps(chart_labels),
        'chart_counts_json': json.dumps(chart_counts),
        'model_metadata': model_metadata,
        'can_predict': _can_predict(request.user),
    }
    return render(request, 'analytics/dashboard.html', context)


@login_required
@require_POST
def predict_project(request, project_pk):
    """Generate/refresh delay risk prediction for a single project."""
    project = get_object_or_404(AcquisitionProject, pk=project_pk)
    if not _can_predict(request.user):
        messages.error(request, 'You do not have permission to generate risk predictions.')
        return redirect('projects:detail', pk=project.pk)

    try:
        prediction = predict_and_save_project(project, user=request.user)
        messages.success(
            request,
            f'Risk prediction updated: {prediction.get_risk_category_display()} '
            f'({prediction.delay_probability:.1f}%).',
        )
    except FileNotFoundError as exc:
        messages.error(request, str(exc))

    return redirect('projects:detail', pk=project.pk)


@login_required
@require_POST
def predict_all_projects(request):
    """Batch-generate risk predictions for all projects."""
    if not _can_predict(request.user):
        messages.error(request, 'You do not have permission to generate risk predictions.')
        return redirect('analytics:dashboard')

    projects = AcquisitionProject.objects.all()
    count = 0
    try:
        for proj in projects:
            predict_and_save_project(proj, user=request.user)
            count += 1
        messages.success(request, f'Generated risk predictions for {count} project(s).')
    except FileNotFoundError as exc:
        messages.error(request, str(exc))

    return redirect('analytics:dashboard')

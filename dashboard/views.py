"""
Views for the dashboard app.
"""

import json
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.db.models import Count
from django.db.models.functions import TruncMonth
from django.utils import timezone

from projects.models import AcquisitionProject


@login_required
def index(request):
    """Main dashboard view — all statistics are read from the database."""
    projects = AcquisitionProject.objects.all()

    # ── Summary card counts ────────────────────────────────────────────────────
    total_projects   = projects.count()
    active_projects  = projects.exclude(project_status__in=['completed', 'on_hold']).count()
    completed_projects = projects.filter(project_status='completed').count()
    attention_projects = projects.filter(
        project_status__in=['at_risk', 'delayed']
    ).count()

    # ── Recent projects table ──────────────────────────────────────────────────
    recent_projects = projects[:10]

    # ── Status distribution (for doughnut chart) ──────────────────────────────
    status_data = (
        projects
        .values('project_status')
        .annotate(count=Count('id'))
        .order_by('project_status')
    )
    status_labels = [
        dict(AcquisitionProject.STATUS_CHOICES).get(s['project_status'], s['project_status'])
        for s in status_data
    ]
    status_counts = [s['count'] for s in status_data]

    # ── Monthly project starts (bar chart — last 12 months) ───────────────────
    twelve_months_ago = (timezone.now().replace(day=1) - timezone.timedelta(days=365)).date()
    monthly_data = (
        projects
        .filter(acquisition_start_date__gte=twelve_months_ago)
        .annotate(month=TruncMonth('acquisition_start_date'))
        .values('month')
        .annotate(count=Count('id'))
        .order_by('month')
    )
    monthly_labels = [m['month'].strftime('%Y-%m') for m in monthly_data if m['month']]
    monthly_counts = [m['count'] for m in monthly_data if m['month']]

    context = {
        'total_projects':      total_projects,
        'active_projects':     active_projects,
        'completed_projects':  completed_projects,
        'attention_projects':  attention_projects,
        'recent_projects':     recent_projects,
        # Serialised for Chart.js
        'status_labels_json':  json.dumps(status_labels),
        'status_counts_json':  json.dumps(status_counts),
        'monthly_labels_json': json.dumps(monthly_labels),
        'monthly_counts_json': json.dumps(monthly_counts),
    }
    return render(request, 'dashboard/index.html', context)


@login_required
def chart_data_api(request):
    """JSON endpoint for refreshing chart data without a full page reload."""
    projects = AcquisitionProject.objects.all()

    status_data = (
        projects
        .values('project_status')
        .annotate(count=Count('id'))
        .order_by('project_status')
    )

    return JsonResponse({
        'status_labels': [
            dict(AcquisitionProject.STATUS_CHOICES).get(s['project_status'], s['project_status'])
            for s in status_data
        ],
        'status_counts': [s['count'] for s in status_data],
    })

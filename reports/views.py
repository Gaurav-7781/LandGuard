"""
Views for LandGuard Phase 4 — Reporting & Export System.
"""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render

from analytics.models import RiskPrediction
from projects.models import AcquisitionProject
from .exporters import export_report_csv, export_report_pdf
from .services import REPORT_TYPES, build_report, parse_and_validate_filters


def _has_report_access(user):
    """Authenticated users with view permission or LandGuard role may view/export reports."""
    if user.is_superuser or user.has_perm('projects.view_acquisitionproject'):
        return True
    return user.groups.filter(name__in=['Administrator', 'Project Officer', 'Viewer']).exists()


@login_required
def report_dashboard(request):
    """Reporting dashboard with report selector, filters, summary cards, and live preview."""
    if not _has_report_access(request.user):
        raise PermissionDenied('You do not have permission to access reports.')

    filters, filter_errors = parse_and_validate_filters(request.GET)
    for err in filter_errors:
        messages.warning(request, err)

    report_data = build_report(filters)

    context = {
        'report_types': REPORT_TYPES,
        'filters': filters,
        'report': report_data,
        'status_choices': AcquisitionProject.STATUS_CHOICES,
        'category_choices': AcquisitionProject.CATEGORY_CHOICES,
        'stage_choices': AcquisitionProject.STAGE_CHOICES,
        'risk_choices': RiskPrediction.RISK_CATEGORY_CHOICES,
        'query_string': request.GET.urlencode(),
    }
    return render(request, 'reports/index.html', context)


@login_required
def export_csv(request):
    """Export the filtered report as UTF-8 CSV."""
    if not _has_report_access(request.user):
        raise PermissionDenied('You do not have permission to export reports.')

    filters, _ = parse_and_validate_filters(request.GET)
    report_data = build_report(filters)
    return export_report_csv(report_data)


@login_required
def export_pdf(request):
    """Export the filtered report as PDF."""
    if not _has_report_access(request.user):
        raise PermissionDenied('You do not have permission to export reports.')

    filters, _ = parse_and_validate_filters(request.GET)
    report_data = build_report(filters)
    return export_report_pdf(report_data)

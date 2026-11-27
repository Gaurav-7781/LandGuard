"""
Reporting engine and filter validation for LandGuard Phase 4.

Supports 8 structured report types:
1. project_summary       - Project Summary Report
2. acquisition_progress  - Land Acquisition Progress Report
3. compensation_status   - Compensation Status Report
4. legal_disputes        - Legal Disputes Report
5. documentation_status  - Documentation Status Report
6. milestone_progress    - Milestone Progress Report
7. predictive_risk       - Predictive Risk Report
8. high_risk_projects    - High-Risk Project Report
"""

from datetime import date
from django.db.models import Count, Q
from django.utils import timezone

from activity.models import ProjectMilestone
from analytics.models import RiskPrediction
from analytics.services import get_model_metadata
from documents.models import ProjectDocument
from projects.models import AcquisitionProject

REPORT_TYPES = [
    ('project_summary',      '1. Project Summary Report'),
    ('acquisition_progress', '2. Land Acquisition Progress Report'),
    ('compensation_status',  '3. Compensation Status Report'),
    ('legal_disputes',       '4. Legal Disputes Report'),
    ('documentation_status', '5. Documentation Status Report'),
    ('milestone_progress',   '6. Milestone Progress Report'),
    ('predictive_risk',      '7. Predictive Risk Report'),
    ('high_risk_projects',   '8. High-Risk Project Report'),
]

VALID_REPORT_KEYS = {k for k, _ in REPORT_TYPES}


def parse_and_validate_filters(params):
    """
    Parse and validate report query parameters.
    Returns (cleaned_filters_dict, validation_errors_list).
    """
    errors = []

    report_type = params.get('report_type', 'project_summary').strip() or 'project_summary'
    if report_type not in VALID_REPORT_KEYS:
        errors.append(f'Invalid report type "{report_type}". Defaulted to Project Summary Report.')
        report_type = 'project_summary'

    location = params.get('location', '').strip()

    status = params.get('status', '').strip()
    valid_statuses = {k for k, _ in AcquisitionProject.STATUS_CHOICES}
    if status and status not in valid_statuses:
        errors.append(f'Invalid project status filter "{status}" ignored.')
        status = ''

    category = params.get('category', '').strip()
    valid_categories = {k for k, _ in AcquisitionProject.CATEGORY_CHOICES}
    if category and category not in valid_categories:
        errors.append(f'Invalid project category filter "{category}" ignored.')
        category = ''

    stage = params.get('stage', '').strip()
    valid_stages = {k for k, _ in AcquisitionProject.STAGE_CHOICES}
    if stage and stage not in valid_stages:
        errors.append(f'Invalid project stage filter "{stage}" ignored.')
        stage = ''

    risk = params.get('risk', '').strip()
    valid_risks = {k for k, _ in RiskPrediction.RISK_CATEGORY_CHOICES} | {'unassessed'}
    if risk and risk not in valid_risks:
        errors.append(f'Invalid risk category filter "{risk}" ignored.')
        risk = ''

    date_from_str = params.get('date_from', '').strip()
    date_to_str = params.get('date_to', '').strip()
    date_from = None
    date_to = None

    if date_from_str:
        try:
            date_from = date.fromisoformat(date_from_str)
        except ValueError:
            errors.append(f'Invalid "From Date" ({date_from_str}); expected YYYY-MM-DD.')
            date_from_str = ''

    if date_to_str:
        try:
            date_to = date.fromisoformat(date_to_str)
        except ValueError:
            errors.append(f'Invalid "To Date" ({date_to_str}); expected YYYY-MM-DD.')
            date_to_str = ''

    if date_from and date_to and date_from > date_to:
        errors.append('"From Date" cannot be after "To Date". Date range filter ignored.')
        date_from = None
        date_to = None
        date_from_str = ''
        date_to_str = ''

    include_history = params.get('history', '').strip() in ('1', 'true', 'on', 'yes')

    filters = {
        'report_type': report_type,
        'location': location,
        'status': status,
        'category': category,
        'stage': stage,
        'risk': risk,
        'date_from': date_from,
        'date_to': date_to,
        'date_from_str': date_from_str,
        'date_to_str': date_to_str,
        'include_history': include_history,
    }
    return filters, errors


def _latest_predictions_map():
    """Return {project_id: latest RiskPrediction} without N+1 queries."""
    latest = {}
    for pred in RiskPrediction.objects.select_related('project').order_by('project_id', '-predicted_at'):
        if pred.project_id not in latest:
            latest[pred.project_id] = pred
    return latest


def _filter_projects(filters, latest_preds=None):
    """Apply common project-level and risk-level filters."""
    qs = AcquisitionProject.objects.all()
    if filters['location']:
        qs = qs.filter(location__icontains=filters['location'])
    if filters['status']:
        qs = qs.filter(project_status=filters['status'])
    if filters['category']:
        qs = qs.filter(project_category=filters['category'])
    if filters['stage']:
        qs = qs.filter(current_stage=filters['stage'])
    if filters['date_from']:
        qs = qs.filter(acquisition_start_date__gte=filters['date_from'])
    if filters['date_to']:
        qs = qs.filter(acquisition_start_date__lte=filters['date_to'])

    projects = list(qs)
    if filters['risk']:
        if latest_preds is None:
            latest_preds = _latest_predictions_map()
        target_risk = filters['risk']
        filtered = []
        for p in projects:
            pred = latest_preds.get(p.id)
            p_risk = pred.risk_category if pred else 'unassessed'
            if p_risk == target_risk:
                filtered.append(p)
        projects = filtered

    return projects


def _describe_active_filters(filters):
    parts = []
    if filters['location']:
        parts.append(f"Location: {filters['location']}")
    if filters['status']:
        parts.append(f"Status: {dict(AcquisitionProject.STATUS_CHOICES).get(filters['status'], filters['status'])}")
    if filters['category']:
        parts.append(f"Category: {dict(AcquisitionProject.CATEGORY_CHOICES).get(filters['category'], filters['category'])}")
    if filters['stage']:
        parts.append(f"Stage: {dict(AcquisitionProject.STAGE_CHOICES).get(filters['stage'], filters['stage'])}")
    if filters['risk']:
        risk_lbl = dict(RiskPrediction.RISK_CATEGORY_CHOICES).get(filters['risk'], 'Not Assessed')
        parts.append(f"Risk: {risk_lbl}")
    if filters['date_from_str'] or filters['date_to_str']:
        parts.append(f"Start Date: {filters['date_from_str'] or '...'} to {filters['date_to_str'] or '...'}")
    return ' | '.join(parts) if parts else 'All Records (No Filters Applied)'


def _fmt_date(d):
    return d.strftime('%Y-%m-%d') if d else 'Not Recorded'


def _fmt_int_or_missing(val):
    return 'Not Recorded' if val is None else str(val)


def build_report(filters):
    """Build structured report data for the selected report type and validated filters."""
    latest_preds = _latest_predictions_map()
    projects = _filter_projects(filters, latest_preds=latest_preds)
    rtype = filters['report_type']
    generated_at = timezone.now()
    filter_summary = _describe_active_filters(filters)

    base = {
        'report_type': rtype,
        'title': dict(REPORT_TYPES).get(rtype, 'Report').split('. ', 1)[-1],
        'generated_at': generated_at,
        'filters_summary': filter_summary,
        'summary_cards': [],
        'columns': [],
        'rows': [],
        'notes': [],
        'extra_sections': [],
    }

    if rtype == 'project_summary':
        total = len(projects)
        active = sum(1 for p in projects if p.project_status not in ('completed', 'on_hold'))
        completed = sum(1 for p in projects if p.project_status == 'completed')
        delayed_or_overdue = sum(1 for p in projects if p.project_status == 'delayed' or p.is_overdue())

        base['summary_cards'] = [
            {'label': 'Total Projects', 'value': total},
            {'label': 'Active Projects', 'value': active},
            {'label': 'Completed Projects', 'value': completed},
            {'label': 'Delayed / Overdue', 'value': delayed_or_overdue},
        ]
        base['columns'] = [
            'Project ID', 'Project Name', 'Location', 'Stage',
            'Status', 'Progress (%)', 'Planned Completion', 'Actual Completion', 'Overdue',
        ]
        base['rows'] = [
            [
                p.project_id,
                p.project_name,
                p.location,
                p.get_current_stage_display(),
                p.get_project_status_display(),
                f'{p.progress_percentage}%',
                _fmt_date(p.expected_completion_date),
                _fmt_date(p.actual_completion_date),
                'Yes' if p.is_overdue() else 'No',
            ]
            for p in projects
        ]

    elif rtype == 'acquisition_progress':
        total_parcels = sum(p.number_of_land_parcels or 0 for p in projects)
        resolved_parcels = sum(p.resolved_land_parcels or 0 for p in projects)
        pending_parcels = sum(p.pending_land_parcels or 0 for p in projects)
        overall_rate = round((resolved_parcels / total_parcels) * 100, 1) if total_parcels else 0.0

        base['summary_cards'] = [
            {'label': 'Total Land Parcels', 'value': total_parcels},
            {'label': 'Resolved Parcels', 'value': resolved_parcels},
            {'label': 'Pending Parcels', 'value': pending_parcels},
            {'label': 'Parcel Completion', 'value': f'{overall_rate}%'},
        ]
        base['columns'] = [
            'Project ID', 'Project Name', 'Location', 'Total Parcels',
            'Resolved', 'Pending', 'Completion (%)', 'Landowners',
        ]
        # Highest pending workload first
        sorted_projects = sorted(projects, key=lambda p: p.pending_land_parcels or 0, reverse=True)
        for p in sorted_projects:
            tot = p.number_of_land_parcels
            res = p.resolved_land_parcels
            pen = p.pending_land_parcels
            comp_str = f'{p.parcel_completion_rate()}%' if tot else 'N/A (0 parcels)'
            owners_str = 'Not Recorded' if p.number_of_landowners is None else str(p.number_of_landowners)
            base['rows'].append([
                p.project_id,
                p.project_name,
                p.location,
                _fmt_int_or_missing(tot),
                _fmt_int_or_missing(res),
                _fmt_int_or_missing(pen),
                comp_str,
                owners_str,
            ])
        base['notes'].append(
            'Projects are ordered by highest pending parcel workload. "Not Recorded" indicates missing data rather than zero.'
        )

    elif rtype == 'compensation_status':
        fully_paid = sum(1 for p in projects if p.compensation_status == 'complete')
        partial = sum(1 for p in projects if p.compensation_status == 'partial')
        not_started = sum(1 for p in projects if p.compensation_status == 'not_started')
        disputed = sum(1 for p in projects if p.compensation_status == 'disputed')

        base['summary_cards'] = [
            {'label': 'Fully Paid', 'value': fully_paid},
            {'label': 'Partially Paid', 'value': partial},
            {'label': 'Not Started', 'value': not_started},
            {'label': 'Disputed', 'value': disputed},
        ]
        base['columns'] = [
            'Project ID', 'Project Name', 'Location', 'Compensation Status',
            'Stage', 'Project Status', 'Progress (%)',
        ]
        incomplete = [p for p in projects if p.compensation_status != 'complete']
        ordered = incomplete + [p for p in projects if p.compensation_status == 'complete']
        base['rows'] = [
            [
                p.project_id,
                p.project_name,
                p.location,
                p.get_compensation_status_display(),
                p.get_current_stage_display(),
                p.get_project_status_display(),
                f'{p.progress_percentage}%',
            ]
            for p in ordered
        ]
        base['notes'].append(
            f'{len(incomplete)} project(s) currently have incomplete or disputed compensation.'
        )

    elif rtype == 'legal_disputes':
        total_disputes = sum(p.legal_dispute_count or 0 for p in projects)
        active_legal = [p for p in projects if p.legal_dispute_status in ('minor', 'major') or (p.legal_dispute_count or 0) > 0]
        major_count = sum(1 for p in projects if p.legal_dispute_status == 'major')

        base['summary_cards'] = [
            {'label': 'Projects Audited', 'value': len(projects)},
            {'label': 'Projects w/ Active Issues', 'value': len(active_legal)},
            {'label': 'Total Legal Disputes', 'value': total_disputes},
            {'label': 'Major Disputes', 'value': major_count},
        ]
        base['columns'] = [
            'Project ID', 'Project Name', 'Location', 'Dispute Status',
            'Dispute Count', 'Progress (%)', 'Latest Risk Class',
        ]
        sorted_legal = sorted(projects, key=lambda p: p.legal_dispute_count or 0, reverse=True)
        for p in sorted_legal:
            pred = latest_preds.get(p.id)
            risk_label = pred.get_risk_category_display() if pred else 'Not Assessed'
            base['rows'].append([
                p.project_id,
                p.project_name,
                p.location,
                p.get_legal_dispute_status_display(),
                str(p.legal_dispute_count),
                f'{p.progress_percentage}%',
                risk_label,
            ])

    elif rtype == 'documentation_status':
        proj_ids = [p.id for p in projects]
        docs = ProjectDocument.objects.filter(project_id__in=proj_ids)
        total_docs = docs.count()
        verified_docs = docs.filter(verification_status='verified').count()
        pending_docs = docs.filter(verification_status='pending').count()
        incomplete_projects = sum(
            1 for p in projects if p.documentation_status in ('pending', 'incomplete', 'in_progress')
        )

        # Document count per project
        doc_counts_by_proj = {
            row['project_id']: row['cnt']
            for row in docs.values('project_id').annotate(cnt=Count('id'))
        }
        verified_by_proj = {
            row['project_id']: row['cnt']
            for row in docs.filter(verification_status='verified').values('project_id').annotate(cnt=Count('id'))
        }

        base['summary_cards'] = [
            {'label': 'Total Documents', 'value': total_docs},
            {'label': 'Verified Docs', 'value': verified_docs},
            {'label': 'Pending Review Docs', 'value': pending_docs},
            {'label': 'Incomplete Doc Projects', 'value': incomplete_projects},
        ]
        base['columns'] = [
            'Project ID', 'Project Name', 'Location', 'Doc Status',
            'Uploaded Docs', 'Verified Docs', 'Progress (%)',
        ]
        for p in projects:
            base['rows'].append([
                p.project_id,
                p.project_name,
                p.location,
                p.get_documentation_status_display(),
                str(doc_counts_by_proj.get(p.id, 0)),
                str(verified_by_proj.get(p.id, 0)),
                f'{p.progress_percentage}%',
            ])

        # Category breakdown table
        cat_map = dict(ProjectDocument.CATEGORY_CHOICES)
        cat_rows = [
            [cat_map.get(r['category'], r['category']), str(r['cnt'])]
            for r in docs.values('category').annotate(cnt=Count('id')).order_by('-cnt')
        ]
        if cat_rows:
            base['extra_sections'].append({
                'title': 'Document Counts by Category',
                'columns': ['Document Category', 'Count'],
                'rows': cat_rows,
            })

    elif rtype == 'milestone_progress':
        proj_ids = [p.id for p in projects]
        milestones = list(
            ProjectMilestone.objects.filter(project_id__in=proj_ids).select_related('project')
        )
        completed_ms = sum(1 for m in milestones if m.status == 'completed')
        pending_ms = sum(1 for m in milestones if m.status in ('pending', 'in_progress'))
        overdue_ms = sum(1 for m in milestones if m.is_overdue())

        base['summary_cards'] = [
            {'label': 'Total Milestones', 'value': len(milestones)},
            {'label': 'Completed', 'value': completed_ms},
            {'label': 'Pending / Active', 'value': pending_ms},
            {'label': 'Overdue Milestones', 'value': overdue_ms},
        ]
        base['columns'] = [
            'Project ID', 'Milestone Title', 'Category', 'Status',
            'Planned Completion', 'Actual Completion', 'Overdue',
        ]
        for m in milestones:
            base['rows'].append([
                m.project.project_id,
                m.title,
                m.get_category_display(),
                m.get_status_display(),
                _fmt_date(m.planned_completion_date),
                _fmt_date(m.actual_completion_date),
                'Yes' if m.is_overdue() else 'No',
            ])

    elif rtype in ('predictive_risk', 'high_risk_projects'):
        high_c = medium_c = low_c = unassessed_c = 0
        for p in projects:
            pred = latest_preds.get(p.id)
            if not pred:
                unassessed_c += 1
            elif pred.risk_category == 'high':
                high_c += 1
            elif pred.risk_category == 'medium':
                medium_c += 1
            else:
                low_c += 1

        if rtype == 'high_risk_projects':
            base['summary_cards'] = [
                {'label': 'High-Risk Projects', 'value': high_c},
                {'label': 'Medium-Risk Projects', 'value': medium_c},
                {'label': 'Low-Risk Projects', 'value': low_c},
                {'label': 'Projects Audited', 'value': len(projects)},
            ]
        else:
            base['summary_cards'] = [
                {'label': 'High Risk (>=65%)', 'value': high_c},
                {'label': 'Medium Risk (35-64%)', 'value': medium_c},
                {'label': 'Low Risk (<35%)', 'value': low_c},
                {'label': 'Not Assessed', 'value': unassessed_c},
            ]

        base['columns'] = [
            'Project ID', 'Project Name', 'Location', 'Risk Category',
            'Delay Prob (%)', 'Top Contributing Factor', 'Top Recommendation',
            'Prediction Timestamp', 'Model Version',
        ]

        if rtype == 'predictive_risk' and filters['include_history']:
            proj_ids = [p.id for p in projects]
            preds_to_show = list(
                RiskPrediction.objects.filter(project_id__in=proj_ids)
                .select_related('project')
                .order_by('-predicted_at')
            )
            for pred in preds_to_show:
                top_f = pred.contributing_factors[0]['factor'] if pred.contributing_factors else '—'
                top_r = pred.recommendations[0] if pred.recommendations else '—'
                base['rows'].append([
                    pred.project.project_id,
                    pred.project.project_name,
                    pred.project.location,
                    pred.get_risk_category_display(),
                    f'{pred.delay_probability:.1f}%',
                    top_f,
                    top_r,
                    pred.predicted_at.strftime('%Y-%m-%d %H:%M'),
                    pred.model_version,
                ])
        else:
            for p in projects:
                pred = latest_preds.get(p.id)
                if rtype == 'high_risk_projects' and (not pred or pred.risk_category != 'high'):
                    continue
                if pred:
                    top_f = pred.contributing_factors[0]['factor'] if pred.contributing_factors else '—'
                    top_r = pred.recommendations[0] if pred.recommendations else '—'
                    base['rows'].append([
                        p.project_id,
                        p.project_name,
                        p.location,
                        pred.get_risk_category_display(),
                        f'{pred.delay_probability:.1f}%',
                        top_f,
                        top_r,
                        pred.predicted_at.strftime('%Y-%m-%d %H:%M'),
                        pred.model_version,
                    ])
                elif rtype == 'predictive_risk':
                    base['rows'].append([
                        p.project_id,
                        p.project_name,
                        p.location,
                        'Not Assessed',
                        '—',
                        '—',
                        'Run risk prediction from project detail or Risk Analysis page.',
                        '—',
                        '—',
                    ])

        meta = get_model_metadata()
        source_type = meta.get('source_info', {}).get('source_type', 'synthetic_academic') if meta else 'synthetic_academic'
        base['notes'].append(
            f'ML Limitations Notice: Active predictions use model trained on "{source_type}" data. '
            'Validation metrics on synthetic data do not represent real-world government performance, and '
            'predicted probabilities indicate statistical risk patterns rather than exact days of delay.'
        )

    return base

"""
Automated tests for LandGuard Phase 4 — Reporting & Export System.
Run with: python manage.py test reports
"""

from datetime import date
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase

from activity.models import ProjectMilestone
from analytics.models import RiskPrediction
from documents.models import ProjectDocument
from projects.models import AcquisitionProject
from reports.services import REPORT_TYPES, build_report, parse_and_validate_filters

User = get_user_model()


def _make_user(username, role=None, is_super=False):
    user = User.objects.create_user(username=username, password='testpass123', is_superuser=is_super)
    if role:
        group, _ = Group.objects.get_or_create(name=role)
        user.groups.add(group)
    return user


def _make_project(project_id='REP-001', **kwargs):
    defaults = {
        'project_id': project_id,
        'project_name': 'Report Test Project',
        'location': 'Pune, Maharashtra',
        'project_category': 'highway',
        'total_land_area': 120.0,
        'number_of_land_parcels': 100,
        'number_of_landowners': 80,
        'resolved_land_parcels': 60,
        'pending_land_parcels': 40,
        'legal_dispute_count': 2,
        'acquisition_start_date': date(2024, 1, 15),
        'expected_completion_date': date(2025, 12, 31),
        'current_stage': 'compensation',
        'project_status': 'at_risk',
        'documentation_status': 'in_progress',
        'legal_dispute_status': 'minor',
        'compensation_status': 'partial',
        'approval_status': 'submitted',
        'environmental_clearance_status': 'approved',
        'progress_percentage': 55,
    }
    defaults.update(kwargs)
    return AcquisitionProject.objects.create(**defaults)


class ReportGenerationTest(TestCase):
    def setUp(self):
        self.p1 = _make_project('REP-001', location='Pune, Maharashtra', project_status='at_risk')
        self.p2 = _make_project(
            'REP-002',
            project_name='Delhi Metro Extension',
            location='Delhi',
            project_category='railway',
            project_status='completed',
            compensation_status='complete',
            legal_dispute_status='none',
            legal_dispute_count=0,
            documentation_status='complete',
            pending_land_parcels=0,
            resolved_land_parcels=100,
            progress_percentage=100,
        )
        ProjectMilestone.objects.create(
            project=self.p1,
            title='Compensation Assessment',
            category='assessment',
            planned_completion_date=date(2020, 1, 1),
            status='pending',
        )
        ProjectDocument.objects.create(
            project=self.p1,
            title='Survey Map',
            category='survey_report',
            file=SimpleUploadedFile('map.pdf', b'%PDF-1.4 test', content_type='application/pdf'),
            verification_status='verified',
        )
        RiskPrediction.objects.create(
            project=self.p1,
            delay_probability=72.5,
            risk_category='high',
            model_version='v1.0.0-phase3',
            model_name='Logistic Regression',
            summary='High delay risk',
            contributing_factors=[{'factor': 'Pending Parcels', 'detail': '40 pending', 'severity': 'high'}],
            recommendations=['Prioritize parcel resolution.'],
        )
        RiskPrediction.objects.create(
            project=self.p2,
            delay_probability=18.0,
            risk_category='low',
            model_version='v1.0.0-phase3',
            model_name='Logistic Regression',
            summary='Low delay risk',
            contributing_factors=[{'factor': 'On Track', 'detail': '100% resolved', 'severity': 'low'}],
            recommendations=['Continue routine monitoring.'],
        )

    def test_all_eight_report_types_render(self):
        for rtype, _ in REPORT_TYPES:
            filters, errors = parse_and_validate_filters({'report_type': rtype})
            self.assertEqual(errors, [])
            data = build_report(filters)
            self.assertEqual(data['report_type'], rtype)
            self.assertTrue(len(data['columns']) > 0)
            self.assertTrue(len(data['summary_cards']) == 4)

    def test_high_risk_report_filters_only_high_risk(self):
        filters, _ = parse_and_validate_filters({'report_type': 'high_risk_projects'})
        data = build_report(filters)
        self.assertEqual(len(data['rows']), 1)
        self.assertEqual(data['rows'][0][0], 'REP-001')

    def test_predictive_risk_uses_latest_prediction_by_default(self):
        RiskPrediction.objects.create(
            project=self.p1,
            delay_probability=68.0,
            risk_category='high',
            model_version='v1.0.0-phase3',
            model_name='Logistic Regression',
            summary='Updated prediction',
            contributing_factors=[{'factor': 'Legal Disputes', 'detail': '2 active', 'severity': 'medium'}],
            recommendations=['Track legal cases.'],
        )
        filters, _ = parse_and_validate_filters({'report_type': 'predictive_risk'})
        data = build_report(filters)
        self.assertEqual(len(data['rows']), 2)

        filters_hist, _ = parse_and_validate_filters({'report_type': 'predictive_risk', 'history': '1'})
        data_hist = build_report(filters_hist)
        self.assertEqual(len(data_hist['rows']), 3)

    def test_invalid_filters_handled_gracefully(self):
        filters, errors = parse_and_validate_filters({
            'report_type': 'nonexistent_type',
            'status': 'bad_status',
            'date_from': '2025-99-99',
            'date_to': '2024-01-01',
        })
        self.assertEqual(filters['report_type'], 'project_summary')
        self.assertEqual(filters['status'], '')
        self.assertTrue(len(errors) >= 3)

        filters_range, errors_range = parse_and_validate_filters({
            'date_from': '2025-12-01',
            'date_to': '2024-01-01',
        })
        self.assertIsNone(filters_range['date_from'])
        self.assertTrue(len(errors_range) == 1)

    def test_empty_dataset_handled(self):
        AcquisitionProject.objects.all().delete()
        for rtype, _ in REPORT_TYPES:
            filters, _ = parse_and_validate_filters({'report_type': rtype})
            data = build_report(filters)
            self.assertEqual(data['rows'], [])


class ReportExportAndPermissionsTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.project = _make_project('EXP-001', location='Mumbai')
        _make_project('EXP-002', location='Chennai', project_status='completed')
        self.viewer = _make_user('rep_viewer', role='Viewer')
        self.plain_user = _make_user('rep_plain')

    def test_unauthenticated_redirected_to_login(self):
        for url in ('/reports/', '/reports/export/csv/', '/reports/export/pdf/'):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 302)
            self.assertIn('login', resp['Location'])

    def test_unauthorized_user_without_role_denied(self):
        self.client.login(username='rep_plain', password='testpass123')
        resp = self.client.get('/reports/')
        self.assertEqual(resp.status_code, 403)

    def test_viewer_can_view_and_filter_reports(self):
        self.client.login(username='rep_viewer', password='testpass123')
        resp = self.client.get('/reports/?report_type=project_summary&location=Mumbai')
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'EXP-001')
        self.assertNotContains(resp, 'EXP-002')

    def test_csv_export_respects_filters_and_utf8(self):
        self.client.login(username='rep_viewer', password='testpass123')
        resp = self.client.get('/reports/export/csv/?report_type=project_summary&location=Mumbai')
        self.assertEqual(resp.status_code, 200)
        self.assertIn('text/csv', resp['Content-Type'])
        content = resp.content.decode('utf-8-sig')
        self.assertIn('EXP-001', content)
        self.assertNotIn('EXP-002', content)
        self.assertIn('Project ID', content)

    def test_pdf_export_valid_pdf(self):
        self.client.login(username='rep_viewer', password='testpass123')
        resp = self.client.get('/reports/export/pdf/?report_type=acquisition_progress')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp['Content-Type'], 'application/pdf')
        self.assertTrue(resp.content.startswith(b'%PDF'))
        self.assertGreater(len(resp.content), 1000)

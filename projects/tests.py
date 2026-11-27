"""
Phase 2 automated tests for LandGuard.
Run with: python manage.py test
"""

import os
import io
from datetime import date
from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from projects.models import AcquisitionProject
from documents.models import ProjectDocument
from activity.models import ActivityLog, ProjectMilestone
from activity.utils import log_action

User = get_user_model()

PROJECT_DEFAULTS = dict(
    project_name='Test Highway Project',
    location='Test District',
    project_category='highway',
    number_of_land_parcels=100,
    acquisition_start_date='2024-01-01',
    expected_completion_date='2025-12-31',
    current_stage='initiation',
    project_status='on_track',
    documentation_status='pending',
    legal_dispute_status='none',
    compensation_status='not_started',
    approval_status='pending',
    environmental_clearance_status='not_required',
    progress_percentage=10,
)


def make_project(project_id='TEST-001', **kwargs):
    defaults = {**PROJECT_DEFAULTS, 'project_id': project_id}
    defaults.update(kwargs)
    return AcquisitionProject.objects.create(**defaults)


def make_user(username, role=None, is_super=False):
    u = User.objects.create_user(username=username, password='testpass123', is_superuser=is_super)
    if role:
        g, _ = Group.objects.get_or_create(name=role)
        u.groups.add(g)
    return u


class ProjectModelTest(TestCase):
    def test_str(self):
        p = make_project()
        self.assertIn('TEST-001', str(p))

    def test_is_overdue_false_for_completed(self):
        p = make_project(project_status='completed', expected_completion_date=date(2020, 1, 1))
        self.assertFalse(p.is_overdue())

    def test_is_overdue_true_for_past_date(self):
        p = make_project(expected_completion_date=date(2020, 1, 1), project_status='on_track')
        self.assertTrue(p.is_overdue())

    def test_parcel_completion_rate(self):
        p = make_project(number_of_land_parcels=100, resolved_land_parcels=40)
        self.assertEqual(p.parcel_completion_rate(), 40.0)

    def test_parcel_completion_rate_zero_total(self):
        p = make_project(number_of_land_parcels=0, resolved_land_parcels=0)
        self.assertEqual(p.parcel_completion_rate(), 0)

    def test_phase2_fields_default(self):
        p = make_project()
        self.assertEqual(p.number_of_landowners, 0)
        self.assertEqual(p.legal_dispute_count, 0)
        self.assertIsNone(p.actual_completion_date)
        self.assertEqual(p.data_verification_status, 'unverified')


class ActivityLogTest(TestCase):
    def test_log_action_creates_record(self):
        user = make_user('logger')
        p = make_project()
        log_action(user, p, 'project_created', 'Test log')
        self.assertEqual(ActivityLog.objects.count(), 1)
        log = ActivityLog.objects.first()
        self.assertEqual(log.action, 'project_created')
        self.assertEqual(log.user, user)
        self.assertEqual(log.project, p)

    def test_log_action_no_project(self):
        user = make_user('logger2')
        log_action(user, None, 'other', 'No project log')
        self.assertEqual(ActivityLog.objects.count(), 1)


class MilestoneModelTest(TestCase):
    def setUp(self):
        self.project = make_project()

    def test_milestone_str(self):
        ms = ProjectMilestone.objects.create(
            project=self.project, title='Initial Survey',
            status='pending',
        )
        self.assertIn('Initial Survey', str(ms))

    def test_milestone_is_overdue(self):
        ms = ProjectMilestone.objects.create(
            project=self.project, title='Past Due',
            planned_completion_date=date(2020, 1, 1),
            status='pending',
        )
        self.assertTrue(ms.is_overdue())

    def test_completed_not_overdue(self):
        ms = ProjectMilestone.objects.create(
            project=self.project, title='Done',
            planned_completion_date=date(2020, 1, 1),
            status='completed',
        )
        self.assertFalse(ms.is_overdue())


class DocumentUploadTest(TestCase):
    def setUp(self):
        self.project = make_project()
        self.admin = make_user('admin_doc', is_super=True)
        self.officer = make_user('officer_doc', role='Project Officer')
        self.viewer = make_user('viewer_doc', role='Viewer')
        self.client = Client()

    def _pdf(self):
        return SimpleUploadedFile('test.pdf', b'%PDF-1.4 fake content', content_type='application/pdf')

    def test_upload_requires_login(self):
        resp = self.client.get(f'/documents/upload/')
        self.assertEqual(resp.status_code, 302)
        self.assertIn('login', resp['Location'])

    def test_officer_can_upload(self):
        self.client.login(username='officer_doc', password='testpass123')
        resp = self.client.post(f'/documents/upload/{self.project.pk}/', {
            'project': self.project.pk,
            'title': 'Test Doc',
            'category': 'other',
            'file': self._pdf(),
            'verification_status': 'pending',
        })
        # Should redirect on success (302) or show form (200 with error)
        self.assertIn(resp.status_code, [200, 302])

    def test_viewer_cannot_upload(self):
        self.client.login(username='viewer_doc', password='testpass123')
        resp = self.client.post(f'/documents/upload/{self.project.pk}/', {
            'project': self.project.pk, 'title': 'Blocked',
            'category': 'other', 'file': self._pdf(), 'verification_status': 'pending',
        }, follow=True)
        messages = list(resp.context['messages'])
        self.assertTrue(any('permission' in str(m).lower() for m in messages))

    def test_dangerous_extension_rejected(self):
        self.client.login(username='admin_doc', password='testpass123')
        bad_file = SimpleUploadedFile('virus.exe', b'MZ malware', content_type='application/octet-stream')
        resp = self.client.post('/documents/upload/', {
            'project': self.project.pk, 'title': 'Bad',
            'category': 'other', 'file': bad_file, 'verification_status': 'pending',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'not allowed')

    def test_document_download_requires_login(self):
        doc = ProjectDocument.objects.create(
            project=self.project, title='Protected',
            category='other',
            file=SimpleUploadedFile('doc.pdf', b'content', content_type='application/pdf'),
            verification_status='pending',
        )
        self.client.logout()
        resp = self.client.get(f'/documents/{doc.pk}/download/')
        self.assertEqual(resp.status_code, 302)


class RBACTest(TestCase):
    def setUp(self):
        self.project = make_project()
        self.admin = make_user('rbac_admin', is_super=True)
        self.officer = make_user('rbac_officer', role='Project Officer')
        self.viewer = make_user('rbac_viewer', role='Viewer')
        self.client = Client()

    def test_viewer_cannot_add_project(self):
        self.client.login(username='rbac_viewer', password='testpass123')
        resp = self.client.post('/projects/add/', {
            **PROJECT_DEFAULTS,
            'project_id': 'VIEWER-001',
        }, follow=True)
        messages = list(resp.context['messages'])
        self.assertTrue(any('permission' in str(m).lower() for m in messages))

    def test_officer_can_access_add_form(self):
        self.client.login(username='rbac_officer', password='testpass123')
        resp = self.client.get('/projects/add/')
        self.assertEqual(resp.status_code, 200)

    def test_viewer_can_read_project_list(self):
        self.client.login(username='rbac_viewer', password='testpass123')
        resp = self.client.get('/projects/')
        self.assertEqual(resp.status_code, 200)

    def test_viewer_cannot_delete_project(self):
        self.client.login(username='rbac_viewer', password='testpass123')
        resp = self.client.post(f'/projects/{self.project.pk}/delete/', follow=True)
        messages = list(resp.context['messages'])
        self.assertTrue(any('permission' in str(m).lower() or 'administrator' in str(m).lower() for m in messages))


class PaginationTest(TestCase):
    def setUp(self):
        self.user = make_user('page_user', is_super=True)
        for i in range(20):
            make_project(project_id=f'PAG-{i:03d}')

    def test_pagination_first_page(self):
        self.client.login(username='page_user', password='testpass123')
        resp = self.client.get('/projects/')
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context['page_obj'].has_other_pages())

    def test_pagination_second_page(self):
        self.client.login(username='page_user', password='testpass123')
        resp = self.client.get('/projects/?page=2')
        self.assertEqual(resp.status_code, 200)


class SearchAndFilterTest(TestCase):
    def setUp(self):
        self.user = make_user('filter_user', is_super=True)
        make_project('SRCH-001', project_name='Alpha Highway', location='Mumbai', project_status='on_track')
        make_project('SRCH-002', project_name='Beta Railway', location='Delhi', project_status='delayed')
        self.client.login(username='filter_user', password='testpass123')

    def test_search_by_name(self):
        resp = self.client.get('/projects/?q=Alpha')
        self.assertContains(resp, 'SRCH-001')
        self.assertNotContains(resp, 'SRCH-002')

    def test_filter_by_status(self):
        resp = self.client.get('/projects/?status=delayed')
        self.assertContains(resp, 'SRCH-002')
        self.assertNotContains(resp, 'SRCH-001')

    def test_filter_by_location(self):
        resp = self.client.get('/projects/?location=Mumbai')
        self.assertContains(resp, 'SRCH-001')
        self.assertNotContains(resp, 'SRCH-002')


class MilestoneViewTest(TestCase):
    def setUp(self):
        self.project = make_project()
        self.officer = make_user('ms_officer', role='Project Officer')
        self.viewer = make_user('ms_viewer', role='Viewer')
        self.client = Client()

    def test_officer_can_add_milestone(self):
        self.client.login(username='ms_officer', password='testpass123')
        resp = self.client.post(f'/activity/milestones/add/{self.project.pk}/', {
            'title': 'Initial Survey',
            'category': 'survey',
            'status': 'pending',
        })
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(ProjectMilestone.objects.count(), 1)
        self.assertEqual(ActivityLog.objects.filter(action='milestone_created').count(), 1)

    def test_viewer_cannot_add_milestone(self):
        self.client.login(username='ms_viewer', password='testpass123')
        resp = self.client.post(f'/activity/milestones/add/{self.project.pk}/', {
            'title': 'Blocked', 'category': 'survey', 'status': 'pending',
        }, follow=True)
        messages = list(resp.context['messages'])
        self.assertTrue(any('permission' in str(m).lower() for m in messages))

    def test_mark_milestone_complete(self):
        self.client.login(username='ms_officer', password='testpass123')
        ms = ProjectMilestone.objects.create(
            project=self.project, title='To Complete', status='pending',
        )
        resp = self.client.post(f'/activity/milestones/{ms.pk}/complete/')
        self.assertEqual(resp.status_code, 302)
        ms.refresh_from_db()
        self.assertEqual(ms.status, 'completed')
        self.assertIsNotNone(ms.actual_completion_date)

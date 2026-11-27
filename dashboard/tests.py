"""
Tests for the dashboard app.
"""

from datetime import date
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.utils import timezone

from projects.models import AcquisitionProject

User = get_user_model()


class DashboardViewTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username='dash_user', password='testpass123')
        self.client.login(username='dash_user', password='testpass123')

    def test_dashboard_empty_database(self):
        resp = self.client.get('/dashboard/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context['total_projects'], 0)

    def test_dashboard_with_recent_project_monthly_trunc(self):
        today = timezone.now().date()
        AcquisitionProject.objects.create(
            project_id='DASH-001',
            project_name='Dashboard Monthly Test',
            location='Pune',
            acquisition_start_date=today,
            expected_completion_date=date(today.year + 1, 12, 31),
        )
        resp = self.client.get('/dashboard/')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(today.strftime('%Y-%m'), resp.context['monthly_labels_json'])

"""
Automated tests for LandGuard Phase 3 — Predictive Analytics & Machine Learning Engine.
Run with: python manage.py test analytics
"""

import tempfile
from datetime import date
from pathlib import Path

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client, TestCase

from activity.models import ActivityLog
from analytics.ml.dataset import ALL_FEATURES, TARGET_COLUMN, generate_synthetic_dataset
from analytics.ml.train import train_and_save_models
from analytics.models import RiskPrediction
from analytics.services import (
    classify_risk,
    extract_features_from_project,
    generate_recommendations,
    load_model_bundle,
    predict_and_save_project,
    predict_from_data,
)
from projects.models import AcquisitionProject

User = get_user_model()


def _make_user(username, role=None, is_super=False):
    user = User.objects.create_user(username=username, password='testpass123', is_superuser=is_super)
    if role:
        group, _ = Group.objects.get_or_create(name=role)
        user.groups.add(group)
    return user


def _make_project(project_id='ML-001', **kwargs):
    defaults = {
        'project_id': project_id,
        'project_name': 'ML Test Acquisition Project',
        'location': 'Pune, Maharashtra',
        'project_category': 'highway',
        'total_land_area': 150.0,
        'project_budget': 250.0,
        'number_of_land_parcels': 100,
        'number_of_landowners': 120,
        'resolved_land_parcels': 80,
        'pending_land_parcels': 20,
        'legal_dispute_count': 0,
        'acquisition_start_date': date(2024, 1, 1),
        'expected_completion_date': date(2026, 1, 1),
        'current_stage': 'approval',
        'project_status': 'on_track',
        'documentation_status': 'complete',
        'legal_dispute_status': 'none',
        'compensation_status': 'complete',
        'approval_status': 'approved',
        'environmental_clearance_status': 'approved',
        'progress_percentage': 80,
    }
    defaults.update(kwargs)
    return AcquisitionProject.objects.create(**defaults)


class DatasetPreparationTest(TestCase):
    def test_synthetic_dataset_shape_and_labels(self):
        df = generate_synthetic_dataset(n_samples=200, random_seed=42)
        self.assertEqual(len(df), 200)
        self.assertTrue((df['data_origin'] == 'synthetic_academic').all())
        self.assertIn(TARGET_COLUMN, df.columns)
        self.assertEqual(set(df[TARGET_COLUMN].unique()), {0, 1})

    def test_no_data_leakage_in_features(self):
        forbidden = {'actual_completion_date', 'project_status', 'is_overdue'}
        self.assertTrue(forbidden.isdisjoint(set(ALL_FEATURES)))

    def test_reproducibility_with_fixed_seed(self):
        df1 = generate_synthetic_dataset(n_samples=100, random_seed=42)
        df2 = generate_synthetic_dataset(n_samples=100, random_seed=42)
        self.assertTrue(df1[TARGET_COLUMN].equals(df2[TARGET_COLUMN]))


class ModelTrainingAndLoadingTest(TestCase):
    def test_train_and_load_bundle(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            meta, bundle_path = train_and_save_models(
                n_synthetic=250,
                random_seed=42,
                artifacts_dir=tmpdir,
            )
            self.assertTrue(Path(bundle_path).exists())
            self.assertIn('logistic_regression', meta['evaluations'])
            self.assertIn('random_forest', meta['evaluations'])
            for model_eval in meta['evaluations'].values():
                for metric in ('accuracy', 'precision', 'recall', 'f1_score', 'roc_auc', 'confusion_matrix'):
                    self.assertIn(metric, model_eval)

            bundle = load_model_bundle(bundle_path=bundle_path, force_reload=True)
            self.assertIn('pipeline', bundle)
            self.assertIn('metadata', bundle)


class RiskClassificationAndRecommendationTest(TestCase):
    def test_risk_thresholds(self):
        self.assertEqual(classify_risk(0.10), 'low')
        self.assertEqual(classify_risk(0.349), 'low')
        self.assertEqual(classify_risk(0.35), 'medium')
        self.assertEqual(classify_risk(0.649), 'medium')
        self.assertEqual(classify_risk(0.65), 'high')
        self.assertEqual(classify_risk(0.95), 'high')

    def test_recommendations_differ_by_project_data(self):
        low_proj = _make_project(project_id='REC-LOW')
        high_proj = _make_project(
            project_id='REC-HIGH',
            resolved_land_parcels=10,
            pending_land_parcels=90,
            legal_dispute_count=12,
            legal_dispute_status='major',
            documentation_status='incomplete',
            compensation_status='disputed',
            approval_status='pending',
            environmental_clearance_status='pending',
            progress_percentage=15,
        )
        low_recs = generate_recommendations(extract_features_from_project(low_proj), project=low_proj)
        high_recs = generate_recommendations(extract_features_from_project(high_proj), project=high_proj)

        self.assertNotEqual(low_recs, high_recs)
        self.assertGreater(len(high_recs), 3)
        self.assertTrue(any('legal' in r.lower() for r in high_recs))
        self.assertTrue(any('compensation' in r.lower() for r in high_recs))
        self.assertTrue(any('environmental' in r.lower() for r in high_recs))


class PredictionServiceTest(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.tmpdir = tempfile.TemporaryDirectory()
        _, cls.bundle_path = train_and_save_models(
            n_synthetic=300,
            random_seed=42,
            artifacts_dir=cls.tmpdir.name,
        )

    @classmethod
    def tearDownClass(cls):
        cls.tmpdir.cleanup()
        super().tearDownClass()

    def test_predict_handles_missing_and_invalid_inputs(self):
        result = predict_from_data(
            {
                'project_budget': None,
                'total_land_area': '',
                'number_of_land_parcels': -5,
                'legal_dispute_count': 'invalid',
                'project_category': 'unknown_cat',
            },
            bundle_path=self.bundle_path,
        )
        self.assertGreaterEqual(result['delay_probability'], 0.0)
        self.assertLessEqual(result['delay_probability'], 100.0)
        self.assertIn(result['risk_category'], ('low', 'medium', 'high'))
        self.assertTrue(len(result['contributing_factors']) > 0)
        self.assertTrue(len(result['recommendations']) > 0)

    def test_predict_and_save_history(self):
        user = _make_user('ml_officer', role='Project Officer')
        proj = _make_project(
            project_id='ML-HIST-01',
            pending_land_parcels=85,
            resolved_land_parcels=15,
            legal_dispute_count=10,
            legal_dispute_status='major',
            documentation_status='incomplete',
            compensation_status='disputed',
            progress_percentage=20,
        )
        pred = predict_and_save_project(proj, user=user, bundle_path=self.bundle_path)
        self.assertEqual(RiskPrediction.objects.filter(project=proj).count(), 1)
        self.assertEqual(pred.predicted_by, user)
        self.assertEqual(ActivityLog.objects.filter(project=proj, action='risk_predicted').count(), 1)


class AnalyticsPermissionsAndUITest(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.tmpdir = tempfile.TemporaryDirectory()
        _, cls.bundle_path = train_and_save_models(
            n_synthetic=250,
            random_seed=42,
            artifacts_dir=cls.tmpdir.name,
        )
        load_model_bundle(bundle_path=cls.bundle_path, force_reload=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmpdir.cleanup()
        super().tearDownClass()

    def setUp(self):
        self.client = Client()
        self.project = _make_project(project_id='UI-ML-01')
        self.officer = _make_user('ui_officer', role='Project Officer')
        self.viewer = _make_user('ui_viewer', role='Viewer')

    def test_analytics_requires_login(self):
        resp = self.client.get('/analytics/')
        self.assertEqual(resp.status_code, 302)
        self.assertIn('login', resp['Location'])

    def test_viewer_can_view_analytics_but_cannot_trigger_prediction(self):
        self.client.login(username='ui_viewer', password='testpass123')
        resp_get = self.client.get('/analytics/')
        self.assertEqual(resp_get.status_code, 200)

        resp_post = self.client.post(f'/analytics/predict/{self.project.pk}/', follow=True)
        self.assertEqual(RiskPrediction.objects.count(), 0)
        msgs = [str(m).lower() for m in resp_post.context['messages']]
        self.assertTrue(any('permission' in m for m in msgs))

    def test_officer_can_trigger_prediction_and_view_detail(self):
        self.client.login(username='ui_officer', password='testpass123')
        resp_post = self.client.post(f'/analytics/predict/{self.project.pk}/')
        self.assertEqual(resp_post.status_code, 302)
        self.assertEqual(RiskPrediction.objects.filter(project=self.project).count(), 1)

        resp_detail = self.client.get(f'/projects/{self.project.pk}/')
        self.assertEqual(resp_detail.status_code, 200)
        self.assertContains(resp_detail, 'Predictive Analytics')

    def test_analytics_filters_work(self):
        self.client.login(username='ui_officer', password='testpass123')
        resp = self.client.get('/analytics/?location=Pune&status=on_track')
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'UI-ML-01')

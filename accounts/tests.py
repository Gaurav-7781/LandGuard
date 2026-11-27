"""
Automated tests for accounts RBAC and environment-gated admin provisioning.
"""

import os
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client, TestCase

User = get_user_model()


class ProvisionAdminCommandTest(TestCase):
    def setUp(self):
        call_command('setup_roles')
        self.client = Client()

    def test_disabled_by_default_does_nothing(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop('ENABLE_ADMIN_PROVISIONING', None)
            call_command('provision_admin')
        self.assertEqual(User.objects.count(), 0)

    def test_explicitly_false_does_nothing(self):
        with patch.dict(os.environ, {
            'ENABLE_ADMIN_PROVISIONING': 'False',
            'PROVISION_ADMIN_USERNAME': 'should_not_exist',
            'PROVISION_ADMIN_PASSWORD': 'StrongPassword123!',
        }):
            call_command('provision_admin')
        self.assertFalse(User.objects.filter(username='should_not_exist').exists())

    def test_invalid_config_fails_safely(self):
        with patch.dict(os.environ, {
            'ENABLE_ADMIN_PROVISIONING': 'True',
            'PROVISION_ADMIN_USERNAME': '',
        }):
            with self.assertRaises(CommandError):
                call_command('provision_admin')

        with patch.dict(os.environ, {
            'ENABLE_ADMIN_PROVISIONING': 'True',
            'PROVISION_ADMIN_USERNAME': 'bad_role_user',
            'PROVISION_ADMIN_ROLE': 'SuperHacker',
        }):
            with self.assertRaises(CommandError):
                call_command('provision_admin')

        with patch.dict(os.environ, {
            'ENABLE_ADMIN_PROVISIONING': 'True',
            'PROVISION_ADMIN_USERNAME': 'new_no_pass',
            'PROVISION_ADMIN_PASSWORD': '',
        }):
            with self.assertRaises(CommandError):
                call_command('provision_admin')
        self.assertEqual(User.objects.count(), 0)

    def test_promote_existing_registered_user_and_preserve_rbac(self):
        # Simulate two self-registered users (plain users with no roles)
        target = User.objects.create_user(username='registered_owner', password='UserPass123!')
        other = User.objects.create_user(username='other_registered', password='UserPass123!')

        # Before provisioning, both get 403 on /reports/
        self.client.login(username='registered_owner', password='UserPass123!')
        self.assertEqual(self.client.get('/reports/').status_code, 403)

        # Promote only registered_owner to Administrator (superuser=True)
        with patch.dict(os.environ, {
            'ENABLE_ADMIN_PROVISIONING': 'True',
            'PROVISION_ADMIN_USERNAME': 'registered_owner',
            'PROVISION_ADMIN_ROLE': 'Administrator',
            'PROVISION_ADMIN_SUPERUSER': 'True',
        }):
            call_command('provision_admin')

        # No duplicate account created
        self.assertEqual(User.objects.filter(username='registered_owner').count(), 1)
        target.refresh_from_db()
        self.assertTrue(target.is_staff)
        self.assertTrue(target.is_superuser)
        self.assertTrue(target.groups.filter(name='Administrator').exists())

        # Promoted user now accesses /reports/
        self.assertEqual(self.client.get('/reports/').status_code, 200)

        # Other registered user remains restricted (403)
        self.client.login(username='other_registered', password='UserPass123!')
        self.assertEqual(self.client.get('/reports/').status_code, 403)

    def test_create_new_admin_idempotent(self):
        env = {
            'ENABLE_ADMIN_PROVISIONING': 'True',
            'PROVISION_ADMIN_USERNAME': 'staging_admin',
            'PROVISION_ADMIN_EMAIL': 'admin@example.com',
            'PROVISION_ADMIN_PASSWORD': 'StagingSecurePassword123!',
            'PROVISION_ADMIN_ROLE': 'Administrator',
            'PROVISION_ADMIN_SUPERUSER': 'True',
        }
        with patch.dict(os.environ, env):
            call_command('provision_admin')
            call_command('provision_admin')

        self.assertEqual(User.objects.filter(username='staging_admin').count(), 1)
        user = User.objects.get(username='staging_admin')
        self.assertTrue(user.check_password('StagingSecurePassword123!'))
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.groups.filter(name='Administrator').exists())

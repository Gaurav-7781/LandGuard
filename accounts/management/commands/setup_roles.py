"""
Management command to set up RBAC groups and permissions.

Usage:
    python manage.py setup_roles
"""

from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType


class Command(BaseCommand):
    help = 'Create LandGuard RBAC groups: Administrator, Project Officer, Viewer'

    def handle(self, *args, **options):
        self._setup_group('Administrator', all_perms=True)
        self._setup_group('Project Officer', officer=True)
        self._setup_group('Viewer', viewer=True)
        self.stdout.write(self.style.SUCCESS('RBAC groups set up successfully.'))

    def _setup_group(self, name, all_perms=False, officer=False, viewer=False):
        group, created = Group.objects.get_or_create(name=name)
        group.permissions.clear()

        if all_perms:
            group.permissions.set(Permission.objects.all())
        elif officer:
            # Can add/change projects, documents, milestones; cannot delete projects
            codenames = [
                'add_acquisitionproject', 'change_acquisitionproject', 'view_acquisitionproject',
                'add_projectdocument', 'change_projectdocument', 'delete_projectdocument', 'view_projectdocument',
                'add_projectmilestone', 'change_projectmilestone', 'delete_projectmilestone', 'view_projectmilestone',
                'view_activitylog',
                'add_riskprediction', 'view_riskprediction',
            ]
            perms = Permission.objects.filter(codename__in=codenames)
            group.permissions.set(perms)
        elif viewer:
            codenames = [
                'view_acquisitionproject',
                'view_projectdocument',
                'view_projectmilestone',
                'view_activitylog',
                'view_riskprediction',
            ]
            perms = Permission.objects.filter(codename__in=codenames)
            group.permissions.set(perms)

        status = 'Created' if created else 'Updated'
        self.stdout.write(f'  {status}: {name}')

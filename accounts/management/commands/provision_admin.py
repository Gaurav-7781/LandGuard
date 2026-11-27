"""
Temporary, environment-variable-gated management command to provision or promote
an explicit administrator/RBAC account without interactive shell access (e.g. Render Free).

Does NOTHING unless ENABLE_ADMIN_PROVISIONING is explicitly set to 'true'/'1'/'yes'.
Never hardcodes or logs credentials.
"""

import os
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError

VALID_ROLES = ('Administrator', 'Project Officer', 'Viewer')


def _is_truthy(val):
    return str(val or '').strip().lower() in ('1', 'true', 'yes')


class Command(BaseCommand):
    help = 'Provision or promote a single explicit admin/RBAC user when ENABLE_ADMIN_PROVISIONING=True.'

    def handle(self, *args, **options):
        if not _is_truthy(os.environ.get('ENABLE_ADMIN_PROVISIONING')):
            self.stdout.write('Admin provisioning is disabled; skipping.')
            return

        username = (os.environ.get('PROVISION_ADMIN_USERNAME') or '').strip()
        email = (os.environ.get('PROVISION_ADMIN_EMAIL') or '').strip()
        password = os.environ.get('PROVISION_ADMIN_PASSWORD') or ''
        role = (os.environ.get('PROVISION_ADMIN_ROLE') or 'Administrator').strip()
        make_superuser = _is_truthy(os.environ.get('PROVISION_ADMIN_SUPERUSER', 'False'))

        if not username:
            raise CommandError('PROVISION_ADMIN_USERNAME must be set when ENABLE_ADMIN_PROVISIONING is enabled.')

        if role not in VALID_ROLES:
            raise CommandError(f'PROVISION_ADMIN_ROLE must be one of: {", ".join(VALID_ROLES)}.')

        try:
            group = Group.objects.get(name=role)
        except Group.DoesNotExist as exc:
            raise CommandError(f'Role group "{role}" does not exist. Run "python manage.py setup_roles" first.') from exc

        User = get_user_model()
        existing = User.objects.filter(username=username).first()

        if existing is None:
            if not password:
                raise CommandError(
                    'PROVISION_ADMIN_PASSWORD must be set when creating a new user '
                    f'(user "{username}" does not exist yet).'
                )
            user, created = User.objects.get_or_create(
                username=username,
                defaults={'email': email},
            )
            if created:
                user.set_password(password)
        else:
            user = existing
            created = False
            if email and not user.email:
                user.email = email
            if password:
                user.set_password(password)

        if make_superuser:
            user.is_staff = True
            user.is_superuser = True

        user.save()
        user.groups.add(group)

        action = 'Created' if created else 'Updated'
        self.stdout.write(
            self.style.SUCCESS(
                f'{action} user "{user.username}" with role "{group.name}" '
                f'(superuser={user.is_superuser}).'
            )
        )

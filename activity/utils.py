"""
Activity app — helper to log actions from any other app.
Usage:
    from activity.utils import log_action
    log_action(request.user, project, 'project_updated', 'Changed stage to Compensation')
"""

from .models import ActivityLog


def log_action(user, project, action, description):
    """Create an ActivityLog entry."""
    ActivityLog.objects.create(
        user=user,
        project=project,
        action=action,
        description=description,
    )

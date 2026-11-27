"""
AcquisitionProject model — Phase 2 extended with analytics fields.
"""

from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.contrib.auth import get_user_model

User = get_user_model()


class AcquisitionProject(models.Model):
    # ── Stage choices ──────────────────────────────────────────────────────────
    STAGE_CHOICES = [
        ('initiation',      'Initiation'),
        ('survey',          'Survey & Assessment'),
        ('notification',    'Notification & Awards'),
        ('documentation',   'Documentation'),
        ('compensation',    'Compensation'),
        ('legal',           'Legal Review'),
        ('approval',        'Government Approval'),
        ('acquisition',     'Land Acquisition'),
        ('handover',        'Handover'),
        ('completed',       'Completed'),
    ]

    STATUS_CHOICES = [
        ('on_track',    'On Track'),
        ('at_risk',     'At Risk'),
        ('delayed',     'Delayed'),
        ('completed',   'Completed'),
        ('on_hold',     'On Hold'),
    ]

    DOC_STATUS_CHOICES = [
        ('pending',     'Pending'),
        ('in_progress', 'In Progress'),
        ('complete',    'Complete'),
        ('incomplete',  'Incomplete'),
    ]

    LEGAL_STATUS_CHOICES = [
        ('none',        'No Dispute'),
        ('minor',       'Minor Dispute'),
        ('major',       'Major Dispute'),
        ('resolved',    'Resolved'),
    ]

    COMPENSATION_STATUS_CHOICES = [
        ('not_started', 'Not Started'),
        ('partial',     'Partially Paid'),
        ('complete',    'Fully Paid'),
        ('disputed',    'Disputed'),
    ]

    APPROVAL_STATUS_CHOICES = [
        ('pending',     'Pending'),
        ('submitted',   'Submitted'),
        ('approved',    'Approved'),
        ('rejected',    'Rejected'),
    ]

    ENV_STATUS_CHOICES = [
        ('not_required',    'Not Required'),
        ('pending',         'Pending'),
        ('submitted',       'Submitted'),
        ('approved',        'Approved'),
        ('rejected',        'Rejected'),
    ]

    CATEGORY_CHOICES = [
        ('highway',         'Highway / Road'),
        ('railway',         'Railway'),
        ('industrial',      'Industrial Zone'),
        ('residential',     'Residential'),
        ('commercial',      'Commercial'),
        ('infrastructure',  'Infrastructure'),
        ('public_utility',  'Public Utility'),
        ('other',           'Other'),
    ]

    VERIFICATION_STATUS_CHOICES = [
        ('unverified',  'Unverified'),
        ('in_review',   'In Review'),
        ('verified',    'Verified'),
        ('rejected',    'Rejected'),
    ]

    # ── Identifiers ────────────────────────────────────────────────────────────
    project_id = models.CharField(
        max_length=20, unique=True, verbose_name='Project ID',
        help_text='Unique project identifier (e.g. LG-2024-001)',
    )
    project_name = models.CharField(max_length=200, verbose_name='Project Name')

    # ── Location & category ────────────────────────────────────────────────────
    location = models.CharField(max_length=200, verbose_name='Location / District')
    project_category = models.CharField(
        max_length=30, choices=CATEGORY_CHOICES, default='other',
        verbose_name='Project Category',
    )

    # ── Land details ───────────────────────────────────────────────────────────
    total_land_area = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True,
        verbose_name='Total Land Area (acres)',
    )
    project_budget = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True,
        verbose_name='Project Budget (Cr INR)',
    )
    number_of_land_parcels = models.PositiveIntegerField(
        default=0, verbose_name='Number of Land Parcels',
    )

    # ── Phase 2: Extended land & landowner data ────────────────────────────────
    number_of_landowners = models.PositiveIntegerField(
        default=0, verbose_name='Number of Landowners',
    )
    resolved_land_parcels = models.PositiveIntegerField(
        default=0, verbose_name='Resolved Land Parcels',
    )
    pending_land_parcels = models.PositiveIntegerField(
        default=0, verbose_name='Pending Land Parcels',
    )
    legal_dispute_count = models.PositiveIntegerField(
        default=0, verbose_name='Number of Legal Disputes',
    )

    # ── Timeline ───────────────────────────────────────────────────────────────
    acquisition_start_date = models.DateField(verbose_name='Acquisition Start Date')
    expected_completion_date = models.DateField(verbose_name='Expected Completion Date')
    actual_completion_date = models.DateField(
        null=True, blank=True, verbose_name='Actual Completion Date',
    )

    # ── Phase 2: Approval & clearance dates ───────────────────────────────────
    approval_submission_date = models.DateField(
        null=True, blank=True, verbose_name='Approval Submission Date',
    )
    approval_received_date = models.DateField(
        null=True, blank=True, verbose_name='Approval Received Date',
    )
    environmental_clearance_date = models.DateField(
        null=True, blank=True, verbose_name='Environmental Clearance Date',
    )

    # ── Status fields ──────────────────────────────────────────────────────────
    current_stage = models.CharField(
        max_length=30, choices=STAGE_CHOICES, default='initiation',
        verbose_name='Current Stage',
    )
    project_status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default='on_track',
        verbose_name='Project Status',
    )
    documentation_status = models.CharField(
        max_length=20, choices=DOC_STATUS_CHOICES, default='pending',
        verbose_name='Documentation Status',
    )
    legal_dispute_status = models.CharField(
        max_length=20, choices=LEGAL_STATUS_CHOICES, default='none',
        verbose_name='Legal Dispute Status',
    )
    compensation_status = models.CharField(
        max_length=20, choices=COMPENSATION_STATUS_CHOICES, default='not_started',
        verbose_name='Compensation Status',
    )
    approval_status = models.CharField(
        max_length=20, choices=APPROVAL_STATUS_CHOICES, default='pending',
        verbose_name='Government Approval Status',
    )
    environmental_clearance_status = models.CharField(
        max_length=20, choices=ENV_STATUS_CHOICES, default='not_required',
        verbose_name='Environmental Clearance Status',
    )

    # ── Progress ───────────────────────────────────────────────────────────────
    progress_percentage = models.PositiveIntegerField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        verbose_name='Progress (%)',
    )

    # ── Phase 2: Data quality ─────────────────────────────────────────────────
    data_verification_status = models.CharField(
        max_length=20, choices=VERIFICATION_STATUS_CHOICES, default='unverified',
        verbose_name='Data Verification Status',
    )
    last_verification_date = models.DateField(
        null=True, blank=True, verbose_name='Last Verification Date',
    )
    data_source = models.CharField(
        max_length=300, blank=True, verbose_name='Data Source / Reference',
    )

    # ── Timestamps ─────────────────────────────────────────────────────────────
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Acquisition Project'
        verbose_name_plural = 'Acquisition Projects'
        permissions = [
            ('can_verify_project', 'Can verify project data'),
        ]

    def __str__(self):
        return f'[{self.project_id}] {self.project_name}'

    def get_status_badge_class(self):
        mapping = {
            'on_track':  'badge-on-track',
            'at_risk':   'badge-at-risk',
            'delayed':   'badge-delayed',
            'completed': 'badge-completed',
            'on_hold':   'badge-on-hold',
        }
        return mapping.get(self.project_status, 'badge-on-hold')

    def is_overdue(self):
        from datetime import date
        from django.utils import timezone
        exp = self.expected_completion_date
        if isinstance(exp, str):
            exp = date.fromisoformat(exp)
        return (
            self.project_status not in ('completed',)
            and timezone.now().date() > exp
        )

    def get_stage_display_short(self):
        return dict(self.STAGE_CHOICES).get(self.current_stage, self.current_stage)

    def parcel_completion_rate(self):
        """Percentage of parcels resolved."""
        if not self.number_of_land_parcels:
            return 0
        return round(self.resolved_land_parcels / self.number_of_land_parcels * 100, 1)

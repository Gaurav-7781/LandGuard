"""
Management command to seed the database with sample acquisition projects.

Usage:
    python manage.py seed_projects
    python manage.py seed_projects --clear   # clears existing records first
"""

from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import date

from projects.models import AcquisitionProject


SAMPLE_PROJECTS = [
    {
        'project_id': 'LG-2023-001',
        'project_name': 'NH-48 Highway Widening — Gurugram Sector',
        'location': 'Gurugram, Haryana',
        'project_category': 'highway',
        'total_land_area': 245.50,
        'number_of_land_parcels': 312,
        'acquisition_start_date': date(2023, 4, 1),
        'expected_completion_date': date(2024, 9, 30),
        'current_stage': 'compensation',
        'project_status': 'delayed',
        'documentation_status': 'complete',
        'legal_dispute_status': 'minor',
        'compensation_status': 'partial',
        'approval_status': 'approved',
        'environmental_clearance_status': 'approved',
        'progress_percentage': 62,
    },
    {
        'project_id': 'LG-2023-002',
        'project_name': 'Pune Metro Phase III — Hinjewadi Extension',
        'location': 'Pune, Maharashtra',
        'project_category': 'railway',
        'total_land_area': 183.75,
        'number_of_land_parcels': 228,
        'acquisition_start_date': date(2023, 6, 15),
        'expected_completion_date': date(2025, 6, 14),
        'current_stage': 'approval',
        'project_status': 'on_track',
        'documentation_status': 'complete',
        'legal_dispute_status': 'none',
        'compensation_status': 'partial',
        'approval_status': 'submitted',
        'environmental_clearance_status': 'approved',
        'progress_percentage': 48,
    },
    {
        'project_id': 'LG-2024-001',
        'project_name': 'Telangana Industrial Corridor — Phase I',
        'location': 'Hyderabad, Telangana',
        'project_category': 'industrial',
        'total_land_area': 520.00,
        'number_of_land_parcels': 614,
        'acquisition_start_date': date(2024, 1, 10),
        'expected_completion_date': date(2025, 12, 31),
        'current_stage': 'documentation',
        'project_status': 'on_track',
        'documentation_status': 'in_progress',
        'legal_dispute_status': 'none',
        'compensation_status': 'not_started',
        'approval_status': 'pending',
        'environmental_clearance_status': 'submitted',
        'progress_percentage': 22,
    },
    {
        'project_id': 'LG-2024-002',
        'project_name': 'Bengaluru Peripheral Ring Road — Southern Segment',
        'location': 'Bengaluru, Karnataka',
        'project_category': 'highway',
        'total_land_area': 378.20,
        'number_of_land_parcels': 489,
        'acquisition_start_date': date(2024, 3, 1),
        'expected_completion_date': date(2026, 2, 28),
        'current_stage': 'survey',
        'project_status': 'at_risk',
        'documentation_status': 'in_progress',
        'legal_dispute_status': 'major',
        'compensation_status': 'not_started',
        'approval_status': 'pending',
        'environmental_clearance_status': 'pending',
        'progress_percentage': 15,
    },
    {
        'project_id': 'LG-2024-003',
        'project_name': 'Rajasthan Solar Park — Jaisalmer Land Block',
        'location': 'Jaisalmer, Rajasthan',
        'project_category': 'public_utility',
        'total_land_area': 1200.00,
        'number_of_land_parcels': 87,
        'acquisition_start_date': date(2024, 2, 20),
        'expected_completion_date': date(2024, 11, 30),
        'current_stage': 'handover',
        'project_status': 'completed',
        'documentation_status': 'complete',
        'legal_dispute_status': 'none',
        'compensation_status': 'complete',
        'approval_status': 'approved',
        'environmental_clearance_status': 'approved',
        'progress_percentage': 100,
    },
    {
        'project_id': 'LG-2024-004',
        'project_name': 'Chennai–Bengaluru Expressway — Tamil Nadu Stretch',
        'location': 'Vellore District, Tamil Nadu',
        'project_category': 'highway',
        'total_land_area': 634.80,
        'number_of_land_parcels': 823,
        'acquisition_start_date': date(2024, 5, 1),
        'expected_completion_date': date(2026, 10, 31),
        'current_stage': 'notification',
        'project_status': 'on_track',
        'documentation_status': 'pending',
        'legal_dispute_status': 'none',
        'compensation_status': 'not_started',
        'approval_status': 'approved',
        'environmental_clearance_status': 'approved',
        'progress_percentage': 10,
    },
    {
        'project_id': 'LG-2024-005',
        'project_name': 'Ahmedabad Smart City — Riverfront Commercial Zone',
        'location': 'Ahmedabad, Gujarat',
        'project_category': 'commercial',
        'total_land_area': 92.40,
        'number_of_land_parcels': 134,
        'acquisition_start_date': date(2024, 7, 1),
        'expected_completion_date': date(2025, 9, 30),
        'current_stage': 'legal',
        'project_status': 'at_risk',
        'documentation_status': 'complete',
        'legal_dispute_status': 'major',
        'compensation_status': 'disputed',
        'approval_status': 'approved',
        'environmental_clearance_status': 'not_required',
        'progress_percentage': 38,
    },
    {
        'project_id': 'LG-2025-001',
        'project_name': 'Delhi–Meerut RRTS — Land Parcel Acquisition Phase II',
        'location': 'Ghaziabad, Uttar Pradesh',
        'project_category': 'railway',
        'total_land_area': 156.30,
        'number_of_land_parcels': 196,
        'acquisition_start_date': date(2025, 1, 15),
        'expected_completion_date': date(2026, 6, 30),
        'current_stage': 'initiation',
        'project_status': 'on_track',
        'documentation_status': 'pending',
        'legal_dispute_status': 'none',
        'compensation_status': 'not_started',
        'approval_status': 'submitted',
        'environmental_clearance_status': 'not_required',
        'progress_percentage': 5,
    },
]


class Command(BaseCommand):
    help = 'Seed the database with sample land acquisition projects for demonstration.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--clear',
            action='store_true',
            help='Clear existing projects before seeding.',
        )

    def handle(self, *args, **options):
        if options['clear']:
            count, _ = AcquisitionProject.objects.all().delete()
            self.stdout.write(self.style.WARNING(f'Cleared {count} existing project(s).'))

        created = 0
        skipped = 0
        for data in SAMPLE_PROJECTS:
            obj, was_created = AcquisitionProject.objects.get_or_create(
                project_id=data['project_id'],
                defaults=data,
            )
            if was_created:
                created += 1
                self.stdout.write(self.style.SUCCESS(f'  Created: {obj}'))
            else:
                skipped += 1
                self.stdout.write(f'  Skipped (already exists): {obj}')

        self.stdout.write(
            self.style.SUCCESS(
                f'\nDone. Created {created} project(s), skipped {skipped} existing.'
            )
        )

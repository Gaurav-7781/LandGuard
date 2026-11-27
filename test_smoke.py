"""
Smoke-test script for LandGuard Phase 1.
Run with: python test_smoke.py
"""

import os
import sys
import django


def run_smoke_tests():
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    sys.path.insert(0, os.path.dirname(__file__))
    django.setup()

    from django.test import Client
    from projects.models import AcquisitionProject

    c = Client()
    passed = 0
    failed = 0

    def check(label, condition):
        nonlocal passed, failed
        status = "PASS" if condition else "FAIL"
        print(f"  [{status}]  {label}")
        if condition:
            passed += 1
        else:
            failed += 1

    print("\n=== LandGuard Phase 1 -- Smoke Tests ===\n")

    # 1. Root redirect
    r = c.get('/')
    check("GET /  ->  302 redirect", r.status_code == 302)

    # 2. Dashboard requires login
    r = c.get('/dashboard/')
    check("GET /dashboard/ (unauth) -> 302 to login",
          r.status_code == 302 and 'login' in r.get('Location', ''))

    # 3. Login page renders
    r = c.get('/accounts/login/')
    check("GET /accounts/login/ -> 200", r.status_code == 200)

    # 4. Register page renders
    r = c.get('/accounts/register/')
    check("GET /accounts/register/ -> 200", r.status_code == 200)

    # 5. Login with valid credentials
    r = c.post('/accounts/login/', {'username': 'admin', 'password': 'admin123'})
    check("POST /accounts/login/ (valid creds) -> 302", r.status_code == 302)

    # 6. Dashboard renders after login
    c.login(username='admin', password='admin123')
    r = c.get('/dashboard/')
    check("GET /dashboard/ (authenticated) -> 200", r.status_code == 200)
    check("Dashboard HTML contains 'Total Projects'", b'Total Projects' in r.content)

    # 7. Dynamic stats from DB
    count = AcquisitionProject.objects.count()
    check(f"Database has projects (found {count})", count > 0)

    # 8. Projects list
    r = c.get('/projects/')
    check("GET /projects/ -> 200", r.status_code == 200)
    check("Projects list renders LG- project IDs", b'LG-' in r.content)

    # 9. Project detail
    p = AcquisitionProject.objects.first()
    r = c.get(f'/projects/{p.pk}/')
    check(f"GET /projects/{p.pk}/ (detail) -> 200", r.status_code == 200)

    # 10. Add project form (GET)
    r = c.get('/projects/add/')
    check("GET /projects/add/ -> 200", r.status_code == 200)

    # 11. Add project (POST)
    r = c.post('/projects/add/', {
        'project_id': 'LG-TEST-999',
        'project_name': 'Test Acquisition Project',
        'location': 'Test District',
        'project_category': 'other',
        'number_of_land_parcels': 10,
        'acquisition_start_date': '2024-01-01',
        'expected_completion_date': '2025-01-01',
        'current_stage': 'initiation',
        'project_status': 'on_track',
        'documentation_status': 'pending',
        'legal_dispute_status': 'none',
        'compensation_status': 'not_started',
        'approval_status': 'pending',
        'environmental_clearance_status': 'not_required',
        'progress_percentage': 0,
    })
    check("POST /projects/add/ -> 302 (saved ok)", r.status_code == 302)
    test_proj = AcquisitionProject.objects.filter(project_id='LG-TEST-999').first()
    check("New project exists in database", test_proj is not None)

    # 12. Edit project (GET)
    if test_proj:
        r = c.get(f'/projects/{test_proj.pk}/edit/')
        check(f"GET /projects/{test_proj.pk}/edit/ -> 200", r.status_code == 200)

    # 13. Delete project (POST)
    if test_proj:
        r = c.post(f'/projects/{test_proj.pk}/delete/')
        check(f"POST /projects/{test_proj.pk}/delete/ -> 302", r.status_code == 302)
        check("Deleted project removed from DB",
              not AcquisitionProject.objects.filter(project_id='LG-TEST-999').exists())

    # 14. Logout
    r = c.get('/accounts/logout/')
    check("GET /accounts/logout/ -> 302", r.status_code == 302)

    # 15. Chart data API
    c.login(username='admin', password='admin123')
    r = c.get('/dashboard/api/chart-data/')
    check("GET /dashboard/api/chart-data/ -> 200 JSON", r.status_code == 200)

    # 16. Search filter
    r = c.get('/projects/?q=Pune')
    check("GET /projects/?q=Pune -> 200", r.status_code == 200)

    # 17. Status filter
    r = c.get('/projects/?status=completed')
    check("GET /projects/?status=completed -> 200", r.status_code == 200)

    print(f"\n{'='*42}")
    print(f"  Results: {passed} passed, {failed} failed out of {passed + failed}")
    print(f"{'='*42}\n")

    sys.exit(0 if failed == 0 else 1)


if __name__ == '__main__':
    run_smoke_tests()

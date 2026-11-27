# LandGuard — Predictive Analytics System for Early Detection of Land Acquisition Delays

LandGuard is a Django-based administrative decision-support platform for monitoring land acquisition projects, managing supporting documents and milestones, predicting delay likelihood with explainable machine learning, and generating structured CSV/PDF reports.

---

## 1. System Architecture

| App / Module | Responsibility |
| :--- | :--- |
| `accounts` | Authentication (login, logout, registration) and RBAC role setup (`setup_roles`) |
| `dashboard` | Executive summary cards, Chart.js status/activity charts, and recent projects |
| `projects` | Core `AcquisitionProject` model, CRUD views, search, filtering, sorting, pagination |
| `documents` | `ProjectDocument` upload, extension/MIME/size validation, authenticated download, delete |
| `activity` | `ProjectMilestone` tracking (timeline & overdue detection) and `ActivityLog` audit trail |
| `analytics` | ML dataset pipeline, Joblib model training (`train_risk_model`), `RiskPrediction` history, explainability & recommendations |
| `reports` | 8 structured administrative reports with UTF-8 CSV and ReportLab PDF export |

---

## 2. Database Schema Summary

1. **`AcquisitionProject` (`projects`)**: `project_id` (unique), `project_name`, `location`, `project_category`, `total_land_area`, `project_budget`, `number_of_land_parcels`, `number_of_landowners`, `resolved_land_parcels`, `pending_land_parcels`, `legal_dispute_count`, `acquisition_start_date`, `expected_completion_date`, `actual_completion_date`, `approval_submission_date`, `approval_received_date`, `environmental_clearance_date`, `current_stage`, `project_status`, `documentation_status`, `legal_dispute_status`, `compensation_status`, `approval_status`, `environmental_clearance_status`, `progress_percentage`, `data_verification_status`, `last_verification_date`, `data_source`, `created_at`, `updated_at`.
2. **`ProjectDocument` (`documents`)**: FK `project`, `title`, `category` (8 categories), `file`, `description`, FK `uploaded_by`, `verification_status`, `uploaded_at`, `updated_at`.
3. **`ProjectMilestone` (`activity`)**: FK `project`, `title`, `description`, `category`, `planned_start_date`, `planned_completion_date`, `actual_completion_date`, `status`, FK `created_by`, `created_at`, `updated_at`.
4. **`ActivityLog` (`activity`)**: FK `user`, FK `project`, `action`, `description`, `timestamp`.
5. **`RiskPrediction` (`analytics`)**: FK `project`, `delay_probability`, `risk_category` (`low`/`medium`/`high`), `predicted_at`, `model_version`, `model_name`, `summary`, JSONFields (`contributing_factors`, `recommendations`, `feature_importance`), FK `predicted_by`.

---

## 3. Local Installation & Setup

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Apply database migrations
python manage.py migrate

# 3. Set up RBAC groups (Administrator, Project Officer, Viewer)
python manage.py setup_roles

# 4. Create an admin user (or use pre-seeded admin / admin123 in dev)
python manage.py createsuperuser

# 5. Seed sample projects
python manage.py seed_projects

# 6. Train and save the ML delay prediction model
python manage.py train_risk_model

# 7. Run development server
python manage.py runserver 8000
```

---

## 4. User Manual

* **Roles & Permissions**:
  * **Administrator**: Full access to all projects, documents, milestones, ML predictions, reports, and Django Admin.
  * **Project Officer**: Create/edit projects, upload/delete documents, manage milestones, and generate risk predictions.
  * **Viewer**: Read-only access to dashboards, projects, documents, activity logs, risk analytics, and CSV/PDF reports.
* **Workflows**:
  * **Projects** (`/projects/`): Search by ID/name/location, filter by status/stage/category/location, sort, paginate, and view tabbed details.
  * **Documents** (`/documents/`): Upload validated files (PDF, Office, images, CSV, TXT, ZIP up to 20 MB; executables blocked) and download securely.
  * **Milestones & Activity** (`/projects/<pk>/`, `/activity/feed/`): Track planned vs. actual dates, mark milestones completed, and inspect overdue flags.
  * **Risk Analysis** (`/analytics/`): View portfolio risk distribution, run batch or per-project delay predictions, inspect contributing factors and tailored recommendations.
  * **Reports** (`/reports/`): Select from 8 report types, apply multi-criteria filters, preview results, and export to **CSV** or **PDF**.

---

## 5. Staging Deployment Guide (Render)

LandGuard includes [`render.yaml`](render.yaml), [`build.sh`](build.sh), [`Procfile`](Procfile), and [`.env.example`](.env.example) for staging deployment on Render:

1. **Database:** Uses `dj-database-url` + `psycopg2-binary` to connect to Render PostgreSQL via `DATABASE_URL` (falls back to local `db.sqlite3` when `DATABASE_URL` is unset).
   - *Note on Render Free PostgreSQL:* Free Render PostgreSQL instances expire after 30 days.
2. **Static Files:** Served via `WhiteNoise` (`CompressedManifestStaticFilesStorage`) after `python manage.py collectstatic --noinput`.
3. **Media / Uploaded Documents:** Render's Free web tier does not support Persistent Disks. Set `AWS_STORAGE_BUCKET_NAME`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_S3_REGION_NAME`, and `AWS_S3_ENDPOINT_URL` to use private S3-compatible object storage (`django-storages`), or mount a Render Persistent Disk on a paid instance and set `DJANGO_MEDIA_ROOT`. All downloads are served behind `@login_required` via `/documents/<pk>/download/`.
4. **ML Model Artifacts:** `analytics/artifacts/risk_model_bundle.joblib` and `model_metadata.json` are loaded from `ML_ARTIFACTS_DIR` (`build.sh` trains them automatically if missing).
5. **Security & Environment Variables:**
   - Set `DJANGO_DEBUG=False`, a 50+ character `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, and `CSRF_TRUSTED_ORIGINS` (Render's `RENDER_EXTERNAL_HOSTNAME` is also auto-detected).
   - Verify production settings with `python manage.py check --deploy`.
6. **Staging URL:** *Pending Render dashboard deployment by project owner.*

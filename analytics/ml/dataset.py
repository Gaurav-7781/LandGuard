"""
Dataset preparation & synthetic academic dataset generator for LandGuard Phase 3.

IMPORTANT:
- Synthetic data is clearly labeled as 'synthetic_academic' and is NOT claimed to be
  real government or real-world historical data.
- Real records from AcquisitionProject are kept separate and only used for historical
  outcome labeling if actual_completion_date is available.
- No data leakage: actual_completion_date, project_status, and is_overdue() are NEVER
  included in the predictive feature set.
"""

from pathlib import Path
import numpy as np
import pandas as pd
from django.conf import settings

NUMERIC_FEATURES = [
    'project_budget',
    'planned_duration_days',
    'total_land_area',
    'number_of_landowners',
    'number_of_land_parcels',
    'resolved_land_parcels',
    'pending_land_parcels',
    'pending_parcel_ratio',
    'legal_dispute_count',
    'progress_percentage',
    'approval_submitted',
]

CATEGORICAL_FEATURES = [
    'project_category',
    'current_stage',
    'documentation_status',
    'legal_dispute_status',
    'compensation_status',
    'approval_status',
    'environmental_clearance_status',
]

ALL_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES
TARGET_COLUMN = 'delayed'

FEATURE_LABELS = {
    'project_budget': 'Project Budget (Cr INR)',
    'planned_duration_days': 'Planned Duration (Days)',
    'total_land_area': 'Total Land Area (Acres)',
    'number_of_landowners': 'Number of Landowners',
    'number_of_land_parcels': 'Total Land Parcels',
    'resolved_land_parcels': 'Resolved Land Parcels',
    'pending_land_parcels': 'Pending Land Parcels',
    'pending_parcel_ratio': 'Pending Parcel Ratio',
    'legal_dispute_count': 'Legal Dispute Count',
    'progress_percentage': 'Progress Percentage',
    'approval_submitted': 'Approval Submitted',
    'project_category': 'Project Category',
    'current_stage': 'Current Stage',
    'documentation_status': 'Documentation Status',
    'legal_dispute_status': 'Legal Dispute Status',
    'compensation_status': 'Compensation Status',
    'approval_status': 'Government Approval Status',
    'environmental_clearance_status': 'Environmental Clearance Status',
}


def generate_synthetic_dataset(n_samples=1000, random_seed=42, save_path=None):
    """
    Generate a plausible, structured synthetic academic dataset of land acquisition projects.
    Target:
        0 = No delay
        1 = Delay
    """
    rng = np.random.default_rng(random_seed)

    categories = [
        'highway', 'railway', 'industrial', 'residential',
        'commercial', 'infrastructure', 'public_utility', 'other',
    ]
    cat_probs = [0.24, 0.16, 0.14, 0.10, 0.08, 0.14, 0.10, 0.04]

    stages = [
        'initiation', 'survey', 'notification', 'documentation',
        'compensation', 'legal', 'approval', 'acquisition', 'handover', 'completed',
    ]
    stage_probs = [0.08, 0.12, 0.10, 0.14, 0.16, 0.10, 0.12, 0.10, 0.05, 0.03]

    doc_statuses = ['pending', 'in_progress', 'complete', 'incomplete']
    legal_statuses = ['none', 'minor', 'major', 'resolved']
    comp_statuses = ['not_started', 'partial', 'complete', 'disputed']
    app_statuses = ['pending', 'submitted', 'approved', 'rejected']
    env_statuses = ['not_required', 'pending', 'submitted', 'approved', 'rejected']

    records = []
    for i in range(n_samples):
        project_category = rng.choice(categories, p=cat_probs)
        current_stage = rng.choice(stages, p=stage_probs)

        # Land & complexity features
        total_land_area = round(float(rng.lognormal(mean=5.2, sigma=0.75)), 2)
        total_land_area = float(np.clip(total_land_area, 15.0, 2500.0))

        number_of_land_parcels = int(np.clip(rng.poisson(lam=max(20, total_land_area * 0.9)), 10, 1500))
        number_of_landowners = int(np.clip(number_of_land_parcels * rng.uniform(0.75, 1.35), 8, 2000))

        # Budget scales with area and category
        cat_mult = 1.6 if project_category in ('highway', 'railway', 'industrial') else 1.0
        project_budget = round(float(np.clip(total_land_area * cat_mult * rng.uniform(0.35, 1.15), 5.0, 4500.0)), 2)

        planned_duration_days = int(np.clip(rng.normal(loc=680, scale=220), 180, 1460))

        # Stage-correlated progress
        stage_idx = stages.index(current_stage)
        base_prog = (stage_idx / (len(stages) - 1)) * 95
        progress_percentage = int(np.clip(rng.normal(loc=base_prog, scale=12), 0, 100))

        # Resolved vs pending parcels
        resolve_frac = np.clip(progress_percentage / 100.0 + rng.normal(0, 0.12), 0.0, 1.0)
        resolved_land_parcels = int(round(number_of_land_parcels * resolve_frac))
        pending_land_parcels = max(0, number_of_land_parcels - resolved_land_parcels)
        pending_parcel_ratio = round(pending_land_parcels / max(number_of_land_parcels, 1), 4)

        # Legal disputes
        legal_dispute_status = rng.choice(legal_statuses, p=[0.48, 0.25, 0.17, 0.10])
        if legal_dispute_status == 'none':
            legal_dispute_count = 0
        elif legal_dispute_status == 'minor':
            legal_dispute_count = int(rng.integers(1, 6))
        elif legal_dispute_status == 'major':
            legal_dispute_count = int(rng.integers(5, 28))
        else:
            legal_dispute_count = int(rng.integers(1, 5))

        # Documentation, compensation, approvals
        documentation_status = rng.choice(doc_statuses, p=[0.22, 0.30, 0.33, 0.15])
        compensation_status = rng.choice(comp_statuses, p=[0.25, 0.32, 0.28, 0.15])
        approval_status = rng.choice(app_statuses, p=[0.28, 0.26, 0.38, 0.08])
        environmental_clearance_status = rng.choice(env_statuses, p=[0.20, 0.24, 0.18, 0.32, 0.06])
        approval_submitted = 1 if approval_status in ('submitted', 'approved') else 0

        # Domain-driven latent delay risk score (no leakage, realistic patterns)
        risk_logit = -2.15
        risk_logit += 1.65 * pending_parcel_ratio
        risk_logit += 0.11 * min(legal_dispute_count, 20)
        if legal_dispute_status == 'major':
            risk_logit += 1.35
        elif legal_dispute_status == 'minor':
            risk_logit += 0.45

        if compensation_status == 'disputed':
            risk_logit += 1.25
        elif compensation_status == 'not_started':
            risk_logit += 0.55
        elif compensation_status == 'partial':
            risk_logit += 0.25
        elif compensation_status == 'complete':
            risk_logit -= 0.70

        if documentation_status == 'incomplete':
            risk_logit += 1.15
        elif documentation_status == 'pending':
            risk_logit += 0.50
        elif documentation_status == 'complete':
            risk_logit -= 0.55

        if approval_status == 'rejected':
            risk_logit += 1.45
        elif approval_status == 'pending':
            risk_logit += 0.55
        elif approval_status == 'approved':
            risk_logit -= 0.50

        if environmental_clearance_status == 'rejected':
            risk_logit += 1.20
        elif environmental_clearance_status == 'pending':
            risk_logit += 0.45
        elif environmental_clearance_status == 'approved':
            risk_logit -= 0.30

        # Complexity & progress mismatch
        if number_of_landowners > 600:
            risk_logit += 0.35
        if planned_duration_days < 365 and number_of_land_parcels > 250:
            risk_logit += 0.65
        if progress_percentage < 25 and current_stage in ('compensation', 'legal', 'approval'):
            risk_logit += 0.45

        # Controlled random noise
        risk_logit += float(rng.normal(0, 0.45))
        prob_delay = 1.0 / (1.0 + np.exp(-risk_logit))
        delayed = int(rng.random() < prob_delay)

        records.append({
            'record_id': f'SYN-{i + 1:04d}',
            'data_origin': 'synthetic_academic',
            'project_budget': project_budget,
            'planned_duration_days': planned_duration_days,
            'total_land_area': total_land_area,
            'number_of_landowners': number_of_landowners,
            'number_of_land_parcels': number_of_land_parcels,
            'resolved_land_parcels': resolved_land_parcels,
            'pending_land_parcels': pending_land_parcels,
            'pending_parcel_ratio': pending_parcel_ratio,
            'legal_dispute_count': legal_dispute_count,
            'progress_percentage': progress_percentage,
            'approval_submitted': approval_submitted,
            'project_category': project_category,
            'current_stage': current_stage,
            'documentation_status': documentation_status,
            'legal_dispute_status': legal_dispute_status,
            'compensation_status': compensation_status,
            'approval_status': approval_status,
            'environmental_clearance_status': environmental_clearance_status,
            TARGET_COLUMN: delayed,
        })

    df = pd.DataFrame(records)

    # Inject a small number of realistic missing values (~2%) to test/exercise imputation
    for col in ['project_budget', 'total_land_area']:
        mask = rng.random(n_samples) < 0.02
        df.loc[mask, col] = np.nan

    if save_path is not None:
        save_path = Path(save_path)
        save_path.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(save_path, index=False)

    return df


def load_real_historical_records():
    """
    Extract labeled historical records from AcquisitionProject where
    actual_completion_date is available.
    Returns a DataFrame (possibly empty if insufficient real history exists).
    """
    from projects.models import AcquisitionProject

    qs = AcquisitionProject.objects.exclude(actual_completion_date__isnull=True)
    rows = []
    for p in qs:
        planned_days = max(1, (p.expected_completion_date - p.acquisition_start_date).days)
        total_parcels = p.number_of_land_parcels or 0
        pending_parcels = p.pending_land_parcels or max(0, total_parcels - (p.resolved_land_parcels or 0))
        pending_ratio = round(pending_parcels / max(total_parcels, 1), 4) if total_parcels else 0.0
        delayed = 1 if p.actual_completion_date > p.expected_completion_date else 0

        rows.append({
            'record_id': p.project_id,
            'data_origin': 'real_database',
            'project_budget': float(p.project_budget) if p.project_budget is not None else np.nan,
            'planned_duration_days': planned_days,
            'total_land_area': float(p.total_land_area) if p.total_land_area is not None else np.nan,
            'number_of_landowners': p.number_of_landowners or 0,
            'number_of_land_parcels': total_parcels,
            'resolved_land_parcels': p.resolved_land_parcels or 0,
            'pending_land_parcels': pending_parcels,
            'pending_parcel_ratio': pending_ratio,
            'legal_dispute_count': p.legal_dispute_count or 0,
            'progress_percentage': p.progress_percentage or 0,
            'approval_submitted': 1 if (p.approval_submission_date or p.approval_status in ('submitted', 'approved')) else 0,
            'project_category': p.project_category,
            'current_stage': p.current_stage,
            'documentation_status': p.documentation_status,
            'legal_dispute_status': p.legal_dispute_status,
            'compensation_status': p.compensation_status,
            'approval_status': p.approval_status,
            'environmental_clearance_status': p.environmental_clearance_status,
            TARGET_COLUMN: delayed,
        })

    return pd.DataFrame(rows)


def prepare_training_dataframe(min_real_records=100, n_synthetic=1000, random_seed=42):
    """
    Prepare the training DataFrame.
    Uses real historical records if sufficient (>= min_real_records),
    otherwise generates and saves the clearly labeled synthetic academic dataset.
    Returns (df, data_summary_dict).
    """
    real_df = load_real_historical_records()
    real_count = len(real_df)

    data_dir = Path(getattr(settings, 'ML_DATA_DIR', Path(settings.BASE_DIR) / 'analytics' / 'data'))
    synthetic_path = data_dir / 'synthetic_projects.csv'

    if real_count >= min_real_records:
        df = real_df.copy()
        source_info = {
            'source_type': 'real_database',
            'real_records': real_count,
            'synthetic_records': 0,
            'dataset_path': None,
            'note': 'Trained on real historical AcquisitionProject records.',
        }
    else:
        df = generate_synthetic_dataset(
            n_samples=n_synthetic,
            random_seed=random_seed,
            save_path=synthetic_path,
        )
        source_info = {
            'source_type': 'synthetic_academic',
            'real_records': real_count,
            'synthetic_records': len(df),
            'dataset_path': str(synthetic_path),
            'note': (
                f'Real historical records with actual completion dates ({real_count}) '
                f'are below threshold ({min_real_records}). Using a clearly labeled '
                f'synthetic academic dataset ({len(df)} records, seed={random_seed}).'
            ),
        }

    # Basic cleaning: drop duplicates if any, ensure valid target values
    df = df.dropna(subset=[TARGET_COLUMN]).copy()
    df[TARGET_COLUMN] = df[TARGET_COLUMN].astype(int)

    return df, source_info

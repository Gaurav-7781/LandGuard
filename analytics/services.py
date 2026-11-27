"""
Prediction, Explainability, and Preventive Recommendation Service for LandGuard Phase 3.
"""

from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from django.conf import settings
from django.utils import timezone

from analytics.ml.dataset import ALL_FEATURES, FEATURE_LABELS
from analytics.models import RiskPrediction
from activity.utils import log_action

_CACHED_BUNDLE = None
_CACHED_PATH = None


def get_risk_thresholds():
    """Return configurable (low_threshold, high_threshold) in 0-1 scale."""
    low = float(getattr(settings, 'RISK_THRESHOLD_LOW', 0.35))
    high = float(getattr(settings, 'RISK_THRESHOLD_HIGH', 0.65))
    return low, high


def classify_risk(probability_0_to_1):
    """
    Classify delay probability (0.0 - 1.0) into ('low'|'medium'|'high').
    Low Risk:    < 35%
    Medium Risk: 35% to < 65%
    High Risk:   >= 65%
    """
    low_t, high_t = get_risk_thresholds()
    if probability_0_to_1 < low_t:
        return 'low'
    if probability_0_to_1 < high_t:
        return 'medium'
    return 'high'


def load_model_bundle(bundle_path=None, force_reload=False):
    """Load the saved Joblib model bundle from disk."""
    global _CACHED_BUNDLE, _CACHED_PATH

    if bundle_path is None:
        artifacts_dir = Path(getattr(settings, 'ML_ARTIFACTS_DIR', Path(settings.BASE_DIR) / 'analytics' / 'artifacts'))
        bundle_path = artifacts_dir / 'risk_model_bundle.joblib'
    else:
        bundle_path = Path(bundle_path)

    if not bundle_path.exists():
        raise FileNotFoundError(
            f'Trained ML model bundle not found at {bundle_path}. '
            'Run "python manage.py train_risk_model" first.'
        )

    if force_reload or _CACHED_BUNDLE is None or _CACHED_PATH != str(bundle_path):
        _CACHED_BUNDLE = joblib.load(bundle_path)
        _CACHED_PATH = str(bundle_path)

    return _CACHED_BUNDLE


def get_model_metadata(bundle_path=None):
    """Return model metadata dict if the model has been trained, else None."""
    try:
        bundle = load_model_bundle(bundle_path=bundle_path)
        return bundle.get('metadata', {})
    except FileNotFoundError:
        return None


def _safe_float(val, default=np.nan):
    if val is None or val == '':
        return default
    try:
        f = float(val)
        return f if np.isfinite(f) and f >= 0 else default
    except (TypeError, ValueError):
        return default


def _safe_int(val, default=0):
    if val is None or val == '':
        return default
    try:
        i = int(val)
        return max(0, i)
    except (TypeError, ValueError):
        return default


def extract_features_from_project(project):
    """
    Extract predictive features from an AcquisitionProject model instance or a dict.
    Strictly excludes actual_completion_date, project_status, and is_overdue() to avoid data leakage.
    """
    if isinstance(project, dict):
        data = project
        start_date = data.get('acquisition_start_date')
        end_date = data.get('expected_completion_date')
        if start_date and end_date and hasattr(end_date, '__sub__') and hasattr(start_date, '__sub__'):
            planned_days = max(1, (end_date - start_date).days)
        else:
            planned_days = _safe_int(data.get('planned_duration_days'), default=365) or 365

        total_parcels = _safe_int(data.get('number_of_land_parcels'), default=0)
        resolved_parcels = _safe_int(data.get('resolved_land_parcels'), default=0)
        raw_pending = data.get('pending_land_parcels')
        pending_parcels = _safe_int(raw_pending, default=max(0, total_parcels - resolved_parcels))
        pending_ratio = round(pending_parcels / max(total_parcels, 1), 4) if total_parcels > 0 else 0.0

        app_status = data.get('approval_status') or 'pending'
        app_sub_date = data.get('approval_submission_date')
        approval_submitted = 1 if (app_sub_date or app_status in ('submitted', 'approved')) else 0

        return {
            'project_budget': _safe_float(data.get('project_budget')),
            'planned_duration_days': planned_days,
            'total_land_area': _safe_float(data.get('total_land_area')),
            'number_of_landowners': _safe_int(data.get('number_of_landowners'), default=0),
            'number_of_land_parcels': total_parcels,
            'resolved_land_parcels': resolved_parcels,
            'pending_land_parcels': pending_parcels,
            'pending_parcel_ratio': pending_ratio,
            'legal_dispute_count': _safe_int(data.get('legal_dispute_count'), default=0),
            'progress_percentage': min(100, _safe_int(data.get('progress_percentage'), default=0)),
            'approval_submitted': approval_submitted,
            'project_category': data.get('project_category') or 'other',
            'current_stage': data.get('current_stage') or 'initiation',
            'documentation_status': data.get('documentation_status') or 'pending',
            'legal_dispute_status': data.get('legal_dispute_status') or 'none',
            'compensation_status': data.get('compensation_status') or 'not_started',
            'approval_status': app_status,
            'environmental_clearance_status': data.get('environmental_clearance_status') or 'not_required',
        }

    # AcquisitionProject instance
    planned_days = 365
    if project.acquisition_start_date and project.expected_completion_date:
        planned_days = max(1, (project.expected_completion_date - project.acquisition_start_date).days)

    total_parcels = _safe_int(project.number_of_land_parcels, default=0)
    resolved_parcels = _safe_int(project.resolved_land_parcels, default=0)
    pending_parcels = _safe_int(project.pending_land_parcels, default=max(0, total_parcels - resolved_parcels))
    if pending_parcels == 0 and total_parcels > 0 and resolved_parcels < total_parcels:
        pending_parcels = total_parcels - resolved_parcels
    pending_ratio = round(pending_parcels / max(total_parcels, 1), 4) if total_parcels > 0 else 0.0

    approval_submitted = 1 if (
        project.approval_submission_date or project.approval_status in ('submitted', 'approved')
    ) else 0

    return {
        'project_budget': _safe_float(project.project_budget),
        'planned_duration_days': planned_days,
        'total_land_area': _safe_float(project.total_land_area),
        'number_of_landowners': _safe_int(project.number_of_landowners, default=0),
        'number_of_land_parcels': total_parcels,
        'resolved_land_parcels': resolved_parcels,
        'pending_land_parcels': pending_parcels,
        'pending_parcel_ratio': pending_ratio,
        'legal_dispute_count': _safe_int(project.legal_dispute_count, default=0),
        'progress_percentage': min(100, _safe_int(project.progress_percentage, default=0)),
        'approval_submitted': approval_submitted,
        'project_category': project.project_category or 'other',
        'current_stage': project.current_stage or 'initiation',
        'documentation_status': project.documentation_status or 'pending',
        'legal_dispute_status': project.legal_dispute_status or 'none',
        'compensation_status': project.compensation_status or 'not_started',
        'approval_status': project.approval_status or 'pending',
        'environmental_clearance_status': project.environmental_clearance_status or 'not_required',
    }


def identify_contributing_factors(features, global_importance):
    """
    Identify project-specific factors contributing to delay risk, ranked by
    severity and model feature importance.
    Note: Feature importance reflects statistical association in training data, not causation.
    """
    importance_map = {item['feature']: item['importance'] for item in global_importance}
    factors = []

    pending_ratio = features['pending_parcel_ratio']
    pending_cnt = features['pending_land_parcels']
    if pending_ratio >= 0.40 or pending_cnt >= 50:
        factors.append({
            'factor': 'High Pending Land Parcels',
            'detail': f'{pending_cnt} pending parcels ({pending_ratio * 100:.0f}% unresolved)',
            'severity': 'high' if pending_ratio >= 0.65 else 'medium',
            'model_weight': importance_map.get('pending_parcel_ratio', 0.0),
        })

    dispute_cnt = features['legal_dispute_count']
    dispute_status = features['legal_dispute_status']
    if dispute_status in ('minor', 'major') or dispute_cnt > 0:
        factors.append({
            'factor': 'Active Legal Disputes',
            'detail': f'Status: {dispute_status.replace("_", " ").title()} ({dispute_cnt} dispute(s))',
            'severity': 'high' if (dispute_status == 'major' or dispute_cnt >= 5) else 'medium',
            'model_weight': importance_map.get('legal_dispute_count', 0.0) + importance_map.get('legal_dispute_status', 0.0),
        })

    comp_status = features['compensation_status']
    if comp_status in ('disputed', 'not_started', 'partial'):
        factors.append({
            'factor': 'Incomplete Compensation',
            'detail': f'Compensation status is "{comp_status.replace("_", " ").title()}"',
            'severity': 'high' if comp_status == 'disputed' else 'medium',
            'model_weight': importance_map.get('compensation_status', 0.0),
        })

    doc_status = features['documentation_status']
    if doc_status in ('incomplete', 'pending', 'in_progress'):
        factors.append({
            'factor': 'Documentation Gaps',
            'detail': f'Documentation status is "{doc_status.replace("_", " ").title()}"',
            'severity': 'high' if doc_status == 'incomplete' else 'medium',
            'model_weight': importance_map.get('documentation_status', 0.0),
        })

    app_status = features['approval_status']
    if app_status in ('pending', 'rejected') or features['approval_submitted'] == 0:
        factors.append({
            'factor': 'Government Approval Delay Risk',
            'detail': f'Approval status is "{app_status.replace("_", " ").title()}"',
            'severity': 'high' if app_status == 'rejected' else 'medium',
            'model_weight': importance_map.get('approval_status', 0.0),
        })

    env_status = features['environmental_clearance_status']
    if env_status in ('pending', 'rejected'):
        factors.append({
            'factor': 'Environmental Clearance Pending/Rejected',
            'detail': f'Environmental clearance is "{env_status.replace("_", " ").title()}"',
            'severity': 'high' if env_status == 'rejected' else 'medium',
            'model_weight': importance_map.get('environmental_clearance_status', 0.0),
        })

    if features['number_of_landowners'] > 400:
        factors.append({
            'factor': 'High Stakeholder Complexity',
            'detail': f'{features["number_of_landowners"]} landowners involved',
            'severity': 'medium',
            'model_weight': importance_map.get('number_of_landowners', 0.0),
        })

    if not factors:
        factors.append({
            'factor': 'No Major Risk Blockers Detected',
            'detail': f'Progress at {features["progress_percentage"]}% with cleared legal and documentation status',
            'severity': 'low',
            'model_weight': importance_map.get('progress_percentage', 0.0),
        })

    severity_rank = {'high': 3, 'medium': 2, 'low': 1}
    factors.sort(key=lambda f: (severity_rank.get(f['severity'], 0), f['model_weight']), reverse=True)
    return factors[:6]


def generate_recommendations(features, project=None):
    """
    Generate rule-based preventive recommendations tailored to the project's actual data.
    Never returns identical boilerplate for all projects.
    """
    recs = []

    pending_ratio = features['pending_parcel_ratio']
    pending_cnt = features['pending_land_parcels']
    if pending_ratio >= 0.35 or pending_cnt >= 30:
        recs.append(
            f'Prioritize landowner resolution and parcel verification for the {pending_cnt} pending land parcels '
            f'({pending_ratio * 100:.0f}% remaining).'
        )

    dispute_cnt = features['legal_dispute_count']
    dispute_status = features['legal_dispute_status']
    if dispute_status in ('minor', 'major') or dispute_cnt > 0:
        recs.append(
            f'Initiate dedicated legal review and case tracking for {dispute_cnt} active legal dispute(s) '
            f'(severity: {dispute_status.replace("_", " ").title()}).'
        )

    comp_status = features['compensation_status']
    if comp_status == 'disputed':
        recs.append('Escalate disputed compensation claims for mediation and award recalculation.')
    elif comp_status in ('not_started', 'partial'):
        recs.append(
            f'Review compensation processing and accelerate disbursement (current status: {comp_status.replace("_", " ")}).'
        )

    doc_status = features['documentation_status']
    if doc_status in ('incomplete', 'pending', 'in_progress'):
        recs.append(
            f'Conduct targeted document verification to resolve gaps (documentation currently {doc_status.replace("_", " ")}).'
        )

    app_status = features['approval_status']
    missing_approval_dates = (
        project is not None
        and not isinstance(project, dict)
        and (project.approval_submission_date is None or project.approval_received_date is None)
    )
    if app_status in ('pending', 'rejected') or (app_status != 'approved' and missing_approval_dates):
        recs.append(
            'Follow up with the relevant government approval authority and update approval submission/receipt dates.'
        )

    env_status = features['environmental_clearance_status']
    if env_status in ('pending', 'submitted', 'rejected'):
        recs.append(
            f'Prioritize environmental clearance review and compliance follow-up (currently {env_status.replace("_", " ")}).'
        )

    if features['progress_percentage'] < 30 and features['planned_duration_days'] <= 450:
        recs.append(
            'Review acquisition milestones and resource allocation; current progress is low relative to planned timeline.'
        )

    if not recs:
        recs.append(
            'Maintain routine milestone monitoring and schedule periodic data verification checks to keep acquisition on track.'
        )

    return recs


def build_risk_explanation(probability_pct, risk_category, factors):
    """Build a clear, non-causal summary explanation for administrators."""
    label_map = {'low': 'Low Risk', 'medium': 'Medium Risk', 'high': 'High Risk'}
    risk_label = label_map.get(risk_category, 'Unknown Risk')
    top_names = [f['factor'] for f in factors[:3]]
    factors_text = ', '.join(top_names) if top_names else 'overall project indicators'
    return (
        f'Estimated delay likelihood is {probability_pct:.1f}% ({risk_label}). '
        f'Key project indicators associated with this assessment: {factors_text}. '
        f'This probability reflects statistical patterns in historical/synthetic training data, not an exact number of delay days.'
    )


def predict_from_data(project_or_dict, bundle_path=None):
    """
    Run prediction without persisting to DB. Useful for testing and validation.
    Returns a dict with probability, risk_category, factors, recommendations, feature_importance, summary, model info.
    """
    bundle = load_model_bundle(bundle_path=bundle_path)
    pipeline = bundle['pipeline']
    metadata = bundle['metadata']

    features = extract_features_from_project(project_or_dict)
    df_row = pd.DataFrame([features])[ALL_FEATURES]

    prob = float(pipeline.predict_proba(df_row)[0][1])
    prob_pct = round(prob * 100.0, 1)
    risk_cat = classify_risk(prob)

    global_importance = metadata.get('feature_importance', [])
    factors = identify_contributing_factors(features, global_importance)
    recommendations = generate_recommendations(features, project=project_or_dict)
    summary = build_risk_explanation(prob_pct, risk_cat, factors)

    return {
        'delay_probability': prob_pct,
        'risk_category': risk_cat,
        'summary': summary,
        'contributing_factors': factors,
        'recommendations': recommendations,
        'feature_importance': global_importance[:8],
        'model_version': metadata.get('model_version', 'unknown'),
        'model_name': metadata.get('selected_model_name', 'Unknown Model'),
        'predicted_at': timezone.now(),
    }


def predict_and_save_project(project, user=None, bundle_path=None):
    """
    Generate a delay prediction for an AcquisitionProject, persist RiskPrediction,
    and record an ActivityLog entry.
    """
    result = predict_from_data(project, bundle_path=bundle_path)
    prediction = RiskPrediction.objects.create(
        project=project,
        delay_probability=result['delay_probability'],
        risk_category=result['risk_category'],
        model_version=result['model_version'],
        model_name=result['model_name'],
        summary=result['summary'],
        contributing_factors=result['contributing_factors'],
        recommendations=result['recommendations'],
        feature_importance=result['feature_importance'],
        predicted_by=user if (user and getattr(user, 'is_authenticated', False)) else None,
    )

    if user and getattr(user, 'is_authenticated', False):
        log_action(
            user,
            project,
            'risk_predicted',
            f'Generated delay risk prediction: {prediction.get_risk_category_display()} '
            f'({prediction.delay_probability:.1f}%) using {prediction.model_name}',
        )

    return prediction

"""
Model training, evaluation, comparison, and persistence pipeline for LandGuard Phase 3.

Trains Logistic Regression and Random Forest Classifier on stratified train/test split,
evaluates both using Accuracy, Precision, Recall, F1-score, Confusion Matrix, and ROC-AUC,
selects the best model by F1-score (with ROC-AUC tiebreaker), and persists with Joblib.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from django.conf import settings
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .dataset import (
    ALL_FEATURES,
    CATEGORICAL_FEATURES,
    FEATURE_LABELS,
    NUMERIC_FEATURES,
    TARGET_COLUMN,
    prepare_training_dataframe,
)

MODEL_VERSION = 'v1.0.0-phase3'


def build_preprocessor():
    """Create the scikit-learn ColumnTransformer for numeric & categorical features."""
    numeric_transformer = Pipeline(steps=[
        ('imputer', SimpleImputer(strategy='median')),
        ('scaler', StandardScaler()),
    ])
    categorical_transformer = Pipeline(steps=[
        ('imputer', SimpleImputer(strategy='most_frequent')),
        ('encoder', OneHotEncoder(handle_unknown='ignore', sparse_output=False)),
    ])
    return ColumnTransformer(
        transformers=[
            ('num', numeric_transformer, NUMERIC_FEATURES),
            ('cat', categorical_transformer, CATEGORICAL_FEATURES),
        ],
        remainder='drop',
    )


def _evaluate_model(pipeline, X_test, y_test):
    """Compute comprehensive classification metrics."""
    y_pred = pipeline.predict(X_test)
    y_prob = pipeline.predict_proba(X_test)[:, 1]
    cm = confusion_matrix(y_test, y_pred).tolist()
    return {
        'accuracy': round(float(accuracy_score(y_test, y_pred)), 4),
        'precision': round(float(precision_score(y_test, y_pred, zero_division=0)), 4),
        'recall': round(float(recall_score(y_test, y_pred, zero_division=0)), 4),
        'f1_score': round(float(f1_score(y_test, y_pred, zero_division=0)), 4),
        'roc_auc': round(float(roc_auc_score(y_test, y_prob)), 4),
        'confusion_matrix': cm,
    }


def _extract_feature_importance(pipeline):
    """
    Aggregate transformed feature importances/coefficients back to base feature names.
    Returns a sorted list of dicts: [{'feature': ..., 'label': ..., 'importance': ...}, ...]
    """
    preprocessor = pipeline.named_steps['preprocessor']
    classifier = pipeline.named_steps['classifier']

    feature_names = preprocessor.get_feature_names_out()
    if hasattr(classifier, 'feature_importances_'):
        raw_weights = classifier.feature_importances_
    elif hasattr(classifier, 'coef_'):
        raw_weights = np.abs(classifier.coef_[0])
    else:
        raw_weights = np.zeros(len(feature_names))

    grouped = {feat: 0.0 for feat in ALL_FEATURES}
    for name, weight in zip(feature_names, raw_weights):
        if name.startswith('num__'):
            base = name[5:]
            if base in grouped:
                grouped[base] += float(weight)
        elif name.startswith('cat__'):
            rest = name[5:]
            for cat_feat in CATEGORICAL_FEATURES:
                if rest.startswith(cat_feat + '_'):
                    grouped[cat_feat] += float(weight)
                    break

    total = sum(grouped.values()) or 1.0
    normalized = [
        {
            'feature': feat,
            'label': FEATURE_LABELS.get(feat, feat),
            'importance': round(val / total * 100.0, 2),
        }
        for feat, val in grouped.items()
    ]
    normalized.sort(key=lambda x: x['importance'], reverse=True)
    return normalized


def train_and_save_models(n_synthetic=1000, random_seed=42, artifacts_dir=None):
    """
    Run the full training pipeline, compare Logistic Regression and Random Forest,
    select the best model, and save artifacts via Joblib.
    """
    df, source_info = prepare_training_dataframe(
        n_synthetic=n_synthetic,
        random_seed=random_seed,
    )

    X = df[ALL_FEATURES].copy()
    y = df[TARGET_COLUMN].copy()

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, stratify=y, random_state=random_seed
    )

    candidates = {
        'logistic_regression': {
            'display_name': 'Logistic Regression',
            'estimator': LogisticRegression(
                max_iter=1000,
                class_weight='balanced',
                random_state=random_seed,
            ),
        },
        'random_forest': {
            'display_name': 'Random Forest Classifier',
            'estimator': RandomForestClassifier(
                n_estimators=200,
                max_depth=10,
                min_samples_leaf=4,
                class_weight='balanced',
                random_state=random_seed,
            ),
        },
    }

    trained_pipelines = {}
    evaluation_results = {}

    for key, cfg in candidates.items():
        pipe = Pipeline(steps=[
            ('preprocessor', build_preprocessor()),
            ('classifier', cfg['estimator']),
        ])
        pipe.fit(X_train, y_train)
        metrics = _evaluate_model(pipe, X_test, y_test)
        metrics['display_name'] = cfg['display_name']
        trained_pipelines[key] = pipe
        evaluation_results[key] = metrics

    # Select best model based on F1-score, with ROC-AUC as tie-breaker (not accuracy alone)
    best_key = max(
        evaluation_results.keys(),
        key=lambda k: (evaluation_results[k]['f1_score'], evaluation_results[k]['roc_auc']),
    )
    best_pipeline = trained_pipelines[best_key]
    best_metrics = evaluation_results[best_key]
    feature_importance = _extract_feature_importance(best_pipeline)

    if artifacts_dir is None:
        artifacts_dir = Path(getattr(settings, 'ML_ARTIFACTS_DIR', Path(settings.BASE_DIR) / 'analytics' / 'artifacts'))
    else:
        artifacts_dir = Path(artifacts_dir)
    artifacts_dir.mkdir(parents=True, exist_ok=True)

    metadata = {
        'model_version': MODEL_VERSION,
        'selected_model_key': best_key,
        'selected_model_name': best_metrics['display_name'],
        'trained_at': datetime.now(timezone.utc).isoformat(),
        'random_seed': random_seed,
        'train_size': len(X_train),
        'test_size': len(X_test),
        'positive_rate_train': round(float(y_train.mean()), 4),
        'positive_rate_test': round(float(y_test.mean()), 4),
        'features': ALL_FEATURES,
        'numeric_features': NUMERIC_FEATURES,
        'categorical_features': CATEGORICAL_FEATURES,
        'target': TARGET_COLUMN,
        'source_info': source_info,
        'evaluations': evaluation_results,
        'feature_importance': feature_importance,
        'selection_criterion': 'Selected by highest F1-score (with ROC-AUC tiebreaker) to balance precision and recall under class imbalance.',
    }

    bundle = {
        'pipeline': best_pipeline,
        'all_pipelines': trained_pipelines,
        'metadata': metadata,
    }

    bundle_path = artifacts_dir / 'risk_model_bundle.joblib'
    meta_path = artifacts_dir / 'model_metadata.json'

    joblib.dump(bundle, bundle_path)
    with open(meta_path, 'w', encoding='utf-8') as f:
        json.dump(metadata, f, indent=2)

    return metadata, bundle_path

"""
Management command to train and evaluate LandGuard delay prediction models.

Usage:
    python manage.py train_risk_model
"""

from django.core.management.base import BaseCommand
from analytics.ml.train import train_and_save_models


class Command(BaseCommand):
    help = 'Train Logistic Regression & Random Forest models and save the best pipeline via Joblib.'

    def add_arguments(self, parser):
        parser.add_argument('--samples', type=int, default=1000, help='Number of synthetic records if real data is insufficient.')
        parser.add_argument('--seed', type=int, default=42, help='Random seed for reproducibility.')

    def handle(self, *args, **options):
        samples = options['samples']
        seed = options['seed']
        self.stdout.write(f'Training LandGuard risk prediction models (seed={seed})...')
        metadata, bundle_path = train_and_save_models(n_synthetic=samples, random_seed=seed)

        self.stdout.write(self.style.SUCCESS(f"\nSaved model bundle to: {bundle_path}"))
        self.stdout.write(f"Dataset source: {metadata['source_info']['source_type']} "
                          f"(train={metadata['train_size']}, test={metadata['test_size']})")

        for key, res in metadata['evaluations'].items():
            self.stdout.write(
                f"\n  {res['display_name']}:"
                f" Acc={res['accuracy']:.4f} | Prec={res['precision']:.4f}"
                f" | Rec={res['recall']:.4f} | F1={res['f1_score']:.4f}"
                f" | AUC={res['roc_auc']:.4f} | CM={res['confusion_matrix']}"
            )

        self.stdout.write(self.style.SUCCESS(
            f"\nSelected model: {metadata['selected_model_name']} ({metadata['model_version']})"
        ))

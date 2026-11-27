#!/usr/bin/env bash
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --noinput
python manage.py migrate --noinput
python manage.py setup_roles

# Ensure ML model bundle exists in staging
if [ ! -f "analytics/artifacts/risk_model_bundle.joblib" ]; then
  python manage.py train_risk_model
fi

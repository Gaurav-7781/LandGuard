# LandGuard — Viva & Presentation Preparation Guide

## 1. Project Overview
* **Title:** LandGuard — Predictive Analytics System for Early Detection of Land Acquisition Delays.
* **Problem Statement:** Infrastructure and public-utility projects frequently stall due to unresolved land parcels, legal disputes, incomplete compensation, documentation gaps, and delayed clearances. LandGuard centralizes acquisition tracking and applies supervised machine learning to flag delay risks early.
* **Tech Stack:** Python 3.12, Django 6.1, SQLite (dev), Bootstrap 5, Chart.js 4, Pandas, NumPy, Scikit-learn, Joblib, ReportLab, WhiteNoise, Gunicorn.

---

## 2. Architecture & Design Decisions
* **Modular Django Apps:** Separated into `accounts`, `dashboard`, `projects`, `documents`, `activity`, `analytics`, and `reports` so each domain has isolated models, views, URLs, and tests.
* **Offline ML Training:** Models are trained offline via `python manage.py train_risk_model` and persisted with `joblib` (`analytics/artifacts/risk_model_bundle.joblib`), never retrained on HTTP page loads.
* **Auditability:** Every create/update/delete/upload/milestone/prediction action is recorded in `ActivityLog` and `RiskPrediction` history.

---

## 3. Machine Learning Methodology
* **Dataset:** Because insufficient real completed historical records (`actual_completion_date`) exist in the initial database, a clearly labeled **synthetic academic dataset** (1,000 records, `random_seed=42`) is generated with domain-driven delay patterns. Real and synthetic records are never mixed or misrepresented.
* **Leakage Prevention:** `actual_completion_date`, `project_status`, and `is_overdue()` are strictly excluded from the 18 predictive features.
* **Preprocessing:** `ColumnTransformer` with `SimpleImputer(median)` + `StandardScaler` for numeric features, and `SimpleImputer(most_frequent)` + `OneHotEncoder(handle_unknown='ignore')` for categorical features.
* **Model Comparison & Selection (80/20 Stratified Split):**
  * **Logistic Regression (`class_weight='balanced'`)**: Accuracy `0.7450`, Precision `0.7451`, Recall `0.7525`, **F1-Score `0.7488`**, **ROC-AUC `0.8049`**, Confusion Matrix `[[73, 26], [25, 76]]`.
  * **Random Forest Classifier (`class_weight='balanced'`)**: Accuracy `0.7450`, Precision `0.7500`, Recall `0.7426`, F1-Score `0.7463`, ROC-AUC `0.7810`, Confusion Matrix `[[74, 25], [26, 75]]`.
  * **Selected:** Logistic Regression based on higher **F1-score** and **ROC-AUC** (not accuracy alone).
* **Risk Thresholds:** Low (`< 35%`), Medium (`35% to < 65%`), High (`>= 65%`) — configurable in `config/settings.py`.
* **Explainability & Recommendations:** Combines model feature weights with project-specific indicators (pending parcel ratio, dispute count, compensation/documentation/approval/environmental gaps) and rule-based preventive recommendations. Feature importance indicates statistical association, not causation.

---

## 4. Security & Testing
* **Security:** `@login_required` on all routes, backend RBAC group checks (`Administrator`, `Project Officer`, `Viewer`), CSRF protection, open-redirect validation (`url_has_allowed_host_and_scheme`), file extension + MIME + 20 MB upload validation, and environment-driven production HTTPS/HSTS/cookie settings (`check --deploy` passes with 0 issues).
* **Testing:** Automated Django test suite (`projects`, `analytics`, `reports`) + Phase 1 smoke test suite (`test_smoke.py`).

---

## 5. Likely Viva Questions & Answers
1. **Why did you choose Logistic Regression over Random Forest?**
   Both achieved 74.5% accuracy, but Logistic Regression achieved higher F1-score (`0.7488` vs `0.7463`) and higher ROC-AUC (`0.8049` vs `0.7810`), giving better calibrated probabilities and recall for delayed projects.
2. **How did you prevent data leakage?**
   Future-outcome fields (`actual_completion_date`, `project_status`, `is_overdue`) are excluded from training and inference; only features available at prediction time are used.
3. **Why use synthetic data?**
   Real historical land acquisition datasets with actual completion dates are not yet accumulated in the database. We generated a reproducible, domain-structured synthetic academic dataset and designed `prepare_training_dataframe()` to switch to real records automatically once `>= 100` completed projects exist.
4. **How is RBAC enforced?**
   Permissions are enforced in backend Python views (`_can_manage`, `_can_predict`, `_has_report_access`), not just by hiding UI buttons. Viewers are blocked from POSTing to project, document, milestone, or prediction endpoints.

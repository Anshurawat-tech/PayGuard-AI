# PayGuard AI

**AI-based payment fraud detection, anomaly monitoring, and payment-success prediction.** This is an independent educational FinTech project. It is not an official Paytm product and is not affiliated with Paytm. The included demo data is synthetically generated and does not represent real customer or payment transactions. Do not use real Paytm customer data.

## What’s included

- Synthetic transaction generator and feature preparation (`src/`), including 10-minute/24-hour velocity, failure ratio, amount-deviation ratio, and device-account concentration signals
- Random Forest training scripts for fraud and payment success (`src/train_fraud_model.py`, `src/train_success_model.py`)
- Isolation Forest anomaly scorer with a transparent heuristic fallback
- Explainable risk signals, separate model fraud probability and transparent composite risk score, and allow / temporary hold / manual review recommendations
- FastAPI API for predictions, transactions, analytics, alert review, feedback, user management, and PDF/CSV reports (`backend/`)
- Streamlit merchant/admin/risk-analyst console with sign-in, overview, transaction explorer, risk checker, alert investigation, analytics, reports, configurable risk bands, and user management (`frontend/app.py`)
- Role-scoped demo API access, password hashing, expiring signed access tokens, and administrator-triggered model training jobs
- Two runnable Jupyter notebooks for exploratory analysis and baseline model comparison
- Pytest coverage for model/data utilities, API workflows, role checks, and exports

The API works immediately with deterministic rule-based prediction fallbacks. Train models from the administrator console or the CLI to use fitted pipelines. Prediction scores from the generated data are for demonstrating software behavior only; they are not validated for real payment decisions. Demo-only accounts are seeded on first run: `merchant@demo.payguard.local` / `demo-merchant`, `analyst@demo.payguard.local` / `demo-analyst`, and `admin@demo.payguard.local` / `demo-admin`. Replace/remove these defaults before any deployment.

## Quick start

Python 3.10+ recommended.

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt

# Use a private secret outside local development; the built-in default is demo-only.
export PAYGUARD_SECRET_KEY="replace-with-a-long-random-secret"
# Run the API (seeds local SQLite with synthetic demo transactions and accounts)
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

Open `http://localhost:8000/docs` for interactive API documentation. In another terminal, start the dashboard:

```bash
streamlit run frontend/app.py --server.address 0.0.0.0
```

The dashboard defaults to the API at `http://127.0.0.1:8000`. To point it elsewhere, set `PAYGUARD_API_URL` in the dashboard process environment. On first launch, use a seeded demo login from the list above, or register a merchant account.

### Run the entire stack with Docker Compose

```bash
# Optional: set a unique long random secret before exposing the app.
export PAYGUARD_SECRET_KEY="replace-with-a-long-random-secret"
docker compose up --build
```

Open `http://localhost:8501` for the app and `http://localhost:8000/docs` for the API. Compose persists the SQLite database and locally trained model artifacts in named volumes.

## Generate data and train models

```bash
python -m src.data_generator          # writes data/raw_transactions.csv
python -m src.preprocessing            # writes data/processed_transactions.csv
python -m src.train_fraud_model
python -m src.train_success_model
python -m src.train_anomaly_model
```

The generator writes `data/raw_transactions.csv`. Model artifacts are saved under `models/` and are intentionally not committed. Fraud evaluation prints precision, recall, F1, and PR-AUC; prioritize precision-recall analysis over accuracy due to class imbalance. The notebooks can be opened from the repository root after installing `jupyterlab` (`pip install jupyterlab`) and launching `jupyter lab`.

## API overview

All `/api/*` routes require a bearer access token except `GET /api/health`, `POST /api/auth/login`, `POST /api/auth/register`, and `POST /api/auth/password-reset/request`. Merchants can view alerts; risk analysts can investigate alerts and submit feedback; admins can manage users, resolve password-reset requests, change risk thresholds, and train models. The demo reset flow is admin-assisted: no email delivery is configured, so administrators verify the requester and share a temporary password out-of-band.

- `POST /api/auth/login`, `POST /api/auth/register`, `POST /api/auth/password-reset/request`, `GET /api/auth/me`, `POST /api/auth/logout`
- `GET /api/users`, `POST /api/users`, `PATCH /api/users/{user_id}` (admin)
- `GET /api/admin/password-reset-requests`, `POST /api/admin/password-reset-requests/{reset_id}/resolve` (admin)
- `GET /api/admin/models`, `POST /api/admin/models/train`, `GET /api/admin/models/jobs` (admin)
- `GET /api/health`
- `POST /api/predict-fraud`
- `POST /api/predict-payment-status`
- `POST /api/detect-anomaly`
- `GET /api/transactions`, `GET /api/transactions/{transaction_id}`, `POST /api/transactions`
- `GET /api/dashboard-summary`, `GET /api/fraud-trends`, `GET /api/monitoring/signals`, `GET /api/payment-success-rate`, `GET /api/failure-reasons`
- `GET /api/alerts`, `PATCH /api/alerts/{alert_id}`
- `GET /api/device-risk`, `GET /api/location-risk`
- `GET /api/settings/risk-thresholds`, `PUT /api/settings/risk-thresholds`
- `POST /api/feedback`, `GET /api/feedback/summary`
- `GET /api/reports/transactions.csv`, `GET /api/reports/summary.pdf`

Example request:

```json
{
  "transaction_amount": 35000,
  "payment_method": "UPI",
  "device_type": "Android",
  "location": "Delhi",
  "is_new_device": true,
  "is_new_location": true,
  "previous_failed_count": 3,
  "ip_risk_score": 0.7
}
```

## Project layout

```text
 data/         Synthetic CSV output and local SQLite database
 notebooks/    Data analysis and model comparison notebooks
 src/          Data, features, models, and explanations
 models/       Locally trained model artifacts (not committed)
 backend/      FastAPI app and SQLite persistence
 frontend/     Streamlit dashboard
 tests/        Automated unit and API tests
```

## Limitations and responsible use

The demo includes basic local accounts and role checks, but this is not production-grade identity, authorization, session revocation, secrets management, tenant isolation, payment gateway integration, or compliance. Demo credentials and a development signing-key fallback are present for local convenience—replace/remove them, configure `PAYGUARD_SECRET_KEY`, and perform a security review before any deployment. Do not expose it publicly with real transaction data. The synthetic labels and simple rules are not an indicator of real-world fraud. Risk scores are not ground truth; recommendations are intended to support human review and should not automatically decline a payment. Before any real deployment, obtain appropriately licensed and anonymized data, run rigorous temporal and bias evaluations, establish privacy/security controls, and validate thresholds with qualified risk teams.

## Tests

```bash
pytest -q
```

# PayGuard AI

**AI-based payment fraud detection, anomaly monitoring, and payment-success prediction.** This is an independent educational FinTech project. It is not an official Paytm product and is not affiliated with Paytm. The included demo data is synthetically generated and does not represent real customer or payment transactions. Do not use real Paytm customer data.

## What’s included

- Synthetic transaction generator and feature preparation (`src/`)
- Random Forest training scripts for fraud and payment success (`src/train_fraud_model.py`, `src/train_success_model.py`)
- Isolation Forest anomaly scorer with a transparent heuristic fallback
- Explainable risk signals, recommendation of allow / temporary hold / manual review
- FastAPI endpoints for predictions, transactions, dashboard summaries, failure breakdowns, and analyst alerts (`backend/`)
- Streamlit merchant and risk-analyst console with overview, transaction explorer, risk checker, alert review, analytics, CSV reports, and configurable risk bands (`frontend/app.py`)
- Analyst prediction feedback and model-agreement summary APIs
- Pytest coverage for basic data and API behavior

The API works immediately with deterministic rule-based prediction fallbacks. Train the models to switch the fraud and success endpoints to their fitted Random Forest pipelines. Prediction scores from the generated data are for demonstrating software behavior only; they are not validated for real payment decisions.

## Quick start

Python 3.10+ recommended.

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt

# Run the API (seeds local SQLite with synthetic demo transactions on first start)
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

Open `http://localhost:8000/docs` for interactive API documentation. In another terminal, start the dashboard:

```bash
streamlit run frontend/app.py --server.address 0.0.0.0
```

The dashboard defaults to the API at `http://127.0.0.1:8000`. To point it elsewhere, set `PAYGUARD_API_URL` in the dashboard process environment.

## Generate data and train models

```bash
python -m src.data_generator          # writes data/raw_transactions.csv
python -m src.preprocessing            # writes data/processed_transactions.csv
python -m src.train_fraud_model
python -m src.train_success_model
python -m src.train_anomaly_model
```

The generator writes `data/raw_transactions.csv`. Model artifacts are saved under `models/` and are intentionally not committed. Fraud evaluation prints precision, recall, F1, and PR-AUC; prioritize precision-recall analysis over accuracy due to class imbalance.

## API overview

- `GET /api/health`
- `POST /api/predict-fraud`
- `POST /api/predict-payment-status`
- `POST /api/detect-anomaly`
- `GET /api/transactions`, `GET /api/transactions/{transaction_id}`, `POST /api/transactions`
- `GET /api/dashboard-summary`, `GET /api/fraud-trends`, `GET /api/payment-success-rate`, `GET /api/failure-reasons`
- `GET /api/alerts`, `PATCH /api/alerts/{alert_id}`
- `GET /api/device-risk`, `GET /api/location-risk`
- `GET /api/settings/risk-thresholds`, `PUT /api/settings/risk-thresholds`
- `POST /api/feedback`, `GET /api/feedback/summary`
- `GET /api/reports/transactions.csv`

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
 notebooks/    Analysis notebooks (planned)
 src/          Data, features, models, and explanations
 models/       Locally trained model artifacts (not committed)
 backend/      FastAPI app and SQLite persistence
 frontend/     Streamlit dashboard
 tests/        Automated unit and API tests
```

## Limitations and responsible use

This prototype has no production authentication, authorization, secrets management, payment gateway integration, or compliance controls. Do not expose it publicly with real transaction data. The synthetic labels and simple rules are not an indicator of real-world fraud. Risk scores are not ground truth; recommendations are intended to support human review and should not automatically decline a payment. Before any real deployment, obtain appropriately licensed and anonymized data, run rigorous temporal and bias evaluations, establish privacy/security controls, and validate thresholds with qualified risk teams.

## Tests

```bash
pytest -q
```

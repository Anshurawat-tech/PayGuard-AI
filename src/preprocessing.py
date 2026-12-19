"""Shared feature preparation for model training and inference."""
from pathlib import Path
import pandas as pd

NUMERIC_FEATURES = ["transaction_amount", "ip_risk_score", "transaction_hour", "is_new_device", "is_new_location", "previous_transaction_count", "previous_failed_count", "transactions_in_last_10_minutes", "transactions_in_last_24_hours", "failure_ratio", "amount_deviation_ratio", "device_account_count", "time_since_last_transaction", "account_age_days", "is_international"]
CATEGORICAL_FEATURES = ["payment_method", "bank_category", "device_type", "operating_system", "location"]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES
DEFAULTS = {"transaction_amount": 0, "ip_risk_score": 0, "transaction_hour": 12, "is_new_device": 0, "is_new_location": 0, "previous_transaction_count": 0, "previous_failed_count": 0, "transactions_in_last_10_minutes": 0, "transactions_in_last_24_hours": 1, "failure_ratio": 0, "amount_deviation_ratio": 1, "device_account_count": 1, "time_since_last_transaction": 0, "account_age_days": 365, "is_international": 0, "payment_method": "UPI", "bank_category": "Other", "device_type": "Android", "operating_system": "Android", "location": "Other"}

def prepare_features(data):
    frame = pd.DataFrame([data]) if isinstance(data, dict) else data.copy()
    for col, default in DEFAULTS.items():
        if col not in frame:
            frame[col] = default
    for col in NUMERIC_FEATURES:
        frame[col] = pd.to_numeric(frame[col], errors="coerce").fillna(DEFAULTS[col])
    for col in CATEGORICAL_FEATURES:
        frame[col] = frame[col].fillna(DEFAULTS[col]).astype(str)
    return frame[FEATURES]

def preprocess_csv(source: str | Path, destination: str | Path) -> pd.DataFrame:
    """Validate a generated CSV, normalize its feature columns, and write a clean copy."""
    frame = pd.read_csv(source)
    if frame.empty:
        raise ValueError("Input transaction CSV is empty")
    prepared = prepare_features(frame)
    output = pd.concat([frame.drop(columns=[c for c in FEATURES if c in frame]), prepared], axis=1)
    output.to_csv(destination, index=False)
    return output

if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    raw, clean = root / "data" / "raw_transactions.csv", root / "data" / "processed_transactions.csv"
    if not raw.exists():
        from src.data_generator import generate_transactions
        raw.parent.mkdir(exist_ok=True)
        generate_transactions().to_csv(raw, index=False)
    preprocess_csv(raw, clean)
    print(f"Saved cleaned data to {clean}")

"""Generate clearly synthetic payment events for local demos and tests."""
from pathlib import Path
import numpy as np
import pandas as pd

SEED = 42
METHODS = ["UPI", "Card", "Wallet", "Net Banking"]
DEVICES = ["Android", "iOS", "Desktop"]
LOCATIONS = ["Delhi", "Mumbai", "Bengaluru", "Hyderabad", "Other"]


def generate_transactions(n: int = 20_000, seed: int = SEED) -> pd.DataFrame:
    if n < 1:
        raise ValueError("n must be positive")
    rng = np.random.default_rng(seed)
    amount = np.clip(rng.lognormal(6.3, 1.0, n), 20, 150_000).round(2)
    new_device = rng.binomial(1, .12, n)
    new_location = rng.binomial(1, .10, n)
    failures = rng.poisson(.45, n).clip(0, 8)
    hour = rng.integers(0, 24, n)
    ip_risk = rng.beta(1.5, 8, n)
    international = rng.binomial(1, .025, n)
    fraud_logit = -5.4 + .000035 * amount + 1.15 * new_device + 1.2 * new_location + .55 * failures + 2.2 * ip_risk + .9 * international + .65 * ((hour < 5) | (hour > 23))
    fraud_prob = 1 / (1 + np.exp(-fraud_logit))
    fraud = rng.binomial(1, fraud_prob)
    methods = rng.choice(METHODS, n, p=[.48, .27, .13, .12])
    devices = rng.choice(DEVICES, n, p=[.61, .19, .20])
    # Failure likelihood depends modestly on channel and retry history.
    fail_prob = np.clip(.07 + .055 * failures + .06 * (methods == "Net Banking") + .04 * (devices == "Android"), .04, .55)
    status = np.where(rng.random(n) < fail_prob, "failed", np.where(rng.random(n) < .008, "pending", "successful"))
    reasons = np.array(["Insufficient balance", "Network timeout", "Bank server issue", "Authentication failure", "Gateway error", "User cancellation"])
    failure_reason = np.where(status == "failed", rng.choice(reasons, n), "")
    now = pd.Timestamp.now(tz="UTC").floor("s")
    timestamps = now - pd.to_timedelta(rng.integers(0, 30 * 24 * 60, n), unit="m")
    return pd.DataFrame({
        "transaction_id": [f"TX{i:06d}" for i in range(1, n + 1)],
        "user_id": [f"U{v:05d}" for v in rng.integers(1, max(2, n // 4), n)],
        "merchant_id": [f"M{v:03d}" for v in rng.integers(1, 51, n)],
        "transaction_amount": amount, "payment_method": methods,
        "bank_category": rng.choice(["Tier 1", "Tier 2", "Other"], n),
        "device_type": devices, "operating_system": np.where(devices == "Android", "Android", np.where(devices == "iOS", "iOS", "Windows")),
        "location": rng.choice(LOCATIONS, n), "ip_risk_score": ip_risk.round(4),
        "transaction_hour": hour, "is_new_device": new_device,
        "is_new_location": new_location, "previous_transaction_count": rng.integers(0, 300, n),
        "previous_failed_count": failures, "time_since_last_transaction": rng.integers(1, 100_000, n),
        "account_age_days": rng.integers(1, 3000, n), "is_international": international,
        "transaction_status": status, "failure_reason": failure_reason,
        "is_fraud": fraud, "created_at": timestamps.astype(str),
    })


def main():
    root = Path(__file__).resolve().parents[1]
    out = root / "data" / "raw_transactions.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    generate_transactions().to_csv(out, index=False)
    print(f"Generated synthetic transactions: {out}")

if __name__ == "__main__":
    main()

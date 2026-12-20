"""Fit an Isolation Forest on generated mostly-normal transaction events."""
from pathlib import Path
import os
import joblib
from src.data_generator import generate_transactions
from src.anomaly_detection import train_anomaly_model
ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = Path(os.getenv("PAYGUARD_MODEL_DIR", str(ROOT / "models")))

def train(n: int = 20_000):
    data = generate_transactions(n)
    # The shared pipeline scales numeric columns and safely encodes categories.
    model = train_anomaly_model(data)
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, MODEL_DIR / "anomaly_model.pkl")
    print(f"Saved unsupervised anomaly model using {n:,} synthetic events")
    return model

if __name__ == "__main__":
    train()

"""Fit an Isolation Forest on generated mostly-normal transaction events."""
from pathlib import Path
import joblib
from sklearn.ensemble import IsolationForest
from src.data_generator import generate_transactions
from src.preprocessing import prepare_features, FEATURES

ROOT = Path(__file__).resolve().parents[1]

def train(n: int = 20_000):
    data = generate_transactions(n)
    # Fit on the unlabeled feature distribution; fraud labels are not used.
    model = IsolationForest(n_estimators=200, contamination="auto", random_state=42, n_jobs=-1)
    model.fit(prepare_features(data[FEATURES]))
    (ROOT / "models").mkdir(exist_ok=True)
    joblib.dump(model, ROOT / "models" / "anomaly_model.pkl")
    print(f"Saved unsupervised anomaly model using {n:,} synthetic events")
    return model

if __name__ == "__main__":
    train()

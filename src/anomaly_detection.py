from pathlib import Path
import joblib
from sklearn.ensemble import IsolationForest
from src.preprocessing import prepare_features

def train_anomaly_model(data):
    model = IsolationForest(n_estimators=150, contamination="auto", random_state=42)
    model.fit(prepare_features(data)); return model

def score_anomaly(tx, model=None):
    path = Path(__file__).resolve().parents[1] / "models" / "anomaly_model.pkl"
    if model is None and path.exists(): model = joblib.load(path)
    if model is None:
        return min(1.0, max(0.0, sum([float(tx.get("transaction_amount", 0) or 0) > 20000, bool(tx.get("is_new_device")), bool(tx.get("is_new_location")), int(tx.get("previous_failed_count", 0) or 0) >= 3]) / 4))
    # IsolationForest's decision function is positive for inliers and negative
    # for outliers. A sigmoid maps that centered margin into an intuitive 0..1 risk.
    import math
    margin = float(model.decision_function(prepare_features(tx))[0])
    return float(1 / (1 + math.exp(max(-40, min(40, margin * 10)))))

"""Categorical-safe Isolation Forest training and scoring helpers."""
from pathlib import Path
import os
import joblib
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.pipeline import Pipeline
from src.preprocessing import prepare_features, NUMERIC_FEATURES, CATEGORICAL_FEATURES


def train_anomaly_model(data, n_estimators: int = 200):
    """Fit an Isolation Forest after scaling numbers and encoding categories."""
    transform = ColumnTransformer([
        ("num", StandardScaler(), NUMERIC_FEATURES),
        ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
    ])
    model = Pipeline([
        ("features", transform),
        ("isolation", IsolationForest(n_estimators=n_estimators, contamination="auto", random_state=42, n_jobs=-1)),
    ])
    model.fit(prepare_features(data))
    return model


def score_anomaly(tx, model=None):
    model_dir = Path(os.getenv("PAYGUARD_MODEL_DIR", str(Path(__file__).resolve().parents[1] / "models")))
    path = model_dir / "anomaly_model.pkl"
    if model is None and path.exists():
        model = joblib.load(path)
    if model is None:
        signals = [
            float(tx.get("transaction_amount", 0) or 0) > 20_000,
            bool(tx.get("is_new_device")),
            bool(tx.get("is_new_location")),
            int(tx.get("previous_failed_count", 0) or 0) >= 3,
            int(tx.get("transactions_in_last_10_minutes", 0) or 0) >= 3,
            float(tx.get("amount_deviation_ratio", 1) or 1) >= 5,
            int(tx.get("device_account_count", 1) or 1) >= 4,
        ]
        return sum(signals) / len(signals)
    # IsolationForest decision margins are positive for inliers, negative for outliers.
    import math
    margin = float(model.decision_function(prepare_features(tx))[0])
    return float(1 / (1 + math.exp(max(-40, min(40, margin * 10)))))

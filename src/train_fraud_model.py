from pathlib import Path
import os
import joblib
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, average_precision_score, precision_recall_curve
from sklearn.model_selection import train_test_split
from src.data_generator import generate_transactions
from src.preprocessing import FEATURES, NUMERIC_FEATURES, CATEGORICAL_FEATURES, prepare_features

ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = Path(os.getenv("PAYGUARD_MODEL_DIR", str(ROOT / "models")))
def train(n=20_000):
    data = generate_transactions(n)
    X = prepare_features(data[FEATURES]); y = data.is_fraud
    transform = ColumnTransformer([("num", Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())]), NUMERIC_FEATURES), ("cat", Pipeline([("impute", SimpleImputer(strategy="most_frequent")), ("onehot", OneHotEncoder(handle_unknown="ignore"))]), CATEGORICAL_FEATURES)])
    model = Pipeline([("features", transform), ("classifier", RandomForestClassifier(n_estimators=180, min_samples_leaf=2, class_weight="balanced_subsample", n_jobs=-1, random_state=42))])
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=.2, random_state=42, stratify=y)
    model.fit(X_train, y_train)
    probs = model.predict_proba(X_test)[:, 1]
    precision, recall, thresholds = precision_recall_curve(y_test, probs)
    f1 = 2 * precision[:-1] * recall[:-1] / (precision[:-1] + recall[:-1] + 1e-12)
    best = int(f1.argmax()) if len(thresholds) else 0
    threshold = float(thresholds[best]) if len(thresholds) else .5
    print(classification_report(y_test, probs >= threshold, zero_division=0))
    print("PR-AUC:", round(average_precision_score(y_test, probs), 4), "| F1-tuned review threshold:", round(threshold, 4))
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, MODEL_DIR / "fraud_model.pkl")
    return model
if __name__ == "__main__": train()

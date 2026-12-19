from pathlib import Path
import joblib
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report
from src.data_generator import generate_transactions
from src.preprocessing import FEATURES, NUMERIC_FEATURES, CATEGORICAL_FEATURES, prepare_features
ROOT = Path(__file__).resolve().parents[1]
def train(n=20_000):
    data = generate_transactions(n); X = prepare_features(data[FEATURES]); y = (data.transaction_status == "successful").astype(int)
    transform = ColumnTransformer([("num", Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())]), NUMERIC_FEATURES), ("cat", Pipeline([("impute", SimpleImputer(strategy="most_frequent")), ("onehot", OneHotEncoder(handle_unknown="ignore"))]), CATEGORICAL_FEATURES)])
    model = Pipeline([("features", transform), ("classifier", RandomForestClassifier(n_estimators=150, class_weight="balanced", n_jobs=-1, random_state=42))])
    a,b,c,d = train_test_split(X,y,test_size=.2,random_state=42,stratify=y); model.fit(a,c); print(classification_report(d, model.predict(b), zero_division=0))
    (ROOT/"models").mkdir(exist_ok=True); joblib.dump(model, ROOT/"models"/"success_model.pkl"); return model
if __name__ == "__main__": train()

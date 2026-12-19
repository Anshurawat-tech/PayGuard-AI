from src.data_generator import generate_transactions
from src.feature_engineering import explain_signals
from src.preprocessing import prepare_features, FEATURES
from src.anomaly_detection import train_anomaly_model, score_anomaly

def test_generator_is_reproducible_and_synthetic():
    first=generate_transactions(100, seed=7); second=generate_transactions(100, seed=7)
    assert first.equals(second)
    assert set(first.is_fraud.unique()) <= {0,1}
    assert len(first)==100

def test_feature_preparation_handles_missing_fields():
    result=prepare_features({"transaction_amount":2500,"is_new_device":True})
    assert list(result.columns)==FEATURES
    assert result.iloc[0].transaction_amount==2500

def test_explanations_include_signals():
    reasons=explain_signals({"transaction_amount":30000,"is_new_device":True,"previous_failed_count":4})
    assert len(reasons)>=3

def test_anomaly_model_encodes_mixed_features():
    sample=generate_transactions(250,seed=23)
    model=train_anomaly_model(sample,n_estimators=12)
    score=score_anomaly({"transaction_amount":85000,"payment_method":"UPI","is_new_device":True,"is_new_location":True},model)
    assert 0 <= score <= 1

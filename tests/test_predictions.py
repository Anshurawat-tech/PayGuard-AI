from src.data_generator import generate_transactions
from src.feature_engineering import explain_signals
from src.preprocessing import prepare_features, FEATURES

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

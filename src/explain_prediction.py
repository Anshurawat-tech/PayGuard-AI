from src.feature_engineering import explain_signals

def explain_prediction(transaction: dict, fraud_probability: float) -> list[str]:
    reasons = explain_signals(transaction)
    if not reasons and fraud_probability >= .5: reasons.append("Model detected a combination of elevated risk signals")
    if not reasons: reasons.append("No major risk indicators were detected")
    return reasons

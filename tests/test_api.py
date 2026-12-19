from fastapi.testclient import TestClient
from backend.main import app
client=TestClient(app)

def test_health_and_summary():
    assert client.get("/api/health").status_code==200
    assert client.get("/api/dashboard-summary").json()["total_transactions"] > 0

def test_predict_fraud_contract():
    response=client.post("/api/predict-fraud",json={"transaction_amount":50000,"is_new_device":True,"is_new_location":True,"previous_failed_count":4,"ip_risk_score":0.8})
    assert response.status_code==200
    result=response.json()
    assert 0 <= result["fraud_probability"] <= 1
    assert result["risk_level"] in {"Low","Medium","High"}
    assert result["recommended_action"] in {"Allow","Temporarily hold","Manual review"}
    assert result["reasons"]

def test_success_prediction_contract():
    response=client.post("/api/predict-payment-status",json={"transaction_amount":900,"payment_method":"UPI"})
    assert response.status_code==200
    assert response.json()["predicted_status"] in {"successful","failed"}

def test_prediction_is_saved_as_investigable_transaction():
    response=client.post("/api/predict-fraud",json={"transaction_amount":75000,"is_new_device":True,"is_new_location":True,"previous_failed_count":5,"ip_risk_score":0.9})
    assert response.status_code==200
    transaction_id=response.json()["transaction_id"]
    detail=client.get(f"/api/transactions/{transaction_id}")
    assert detail.status_code==200
    assert detail.json()["predictions"]
    assert client.get("/api/reports/transactions.csv").headers["content-type"].startswith("text/csv")

def test_risk_settings_and_analyst_feedback():
    settings=client.get("/api/settings/risk-thresholds").json()
    assert settings["medium_threshold"] < settings["high_threshold"]
    assert client.put("/api/settings/risk-thresholds",json={"medium_threshold":0.8,"high_threshold":0.7}).status_code==422
    prediction=client.post("/api/predict-fraud",json={"transaction_amount":45000,"is_new_device":True,"previous_failed_count":4}).json()
    detail=client.get(f"/api/transactions/{prediction['transaction_id']}").json()
    prediction_id=detail["predictions"][0]["prediction_id"]
    feedback=client.post("/api/feedback",json={"prediction_id":prediction_id,"actual_result":"fraud","is_prediction_correct":True})
    assert feedback.status_code==200
    assert client.get("/api/feedback/summary").json()["reviewed_predictions"] > 0

def test_analytics_dimensions():
    assert client.get("/api/device-risk").status_code==200
    assert client.get("/api/location-risk").status_code==200

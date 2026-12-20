from fastapi.testclient import TestClient
import uuid
from backend.main import app

public=TestClient(app)
def _token(email,password):
    response=public.post("/api/auth/login",json={"email":email,"password":password})
    assert response.status_code==200, response.text
    return response.json()["access_token"]

client=TestClient(app,headers={"Authorization":f"Bearer {_token('analyst@demo.payguard.local','demo-analyst')}"})
admin=TestClient(app,headers={"Authorization":f"Bearer {_token('admin@demo.payguard.local','demo-admin')}"})
merchant=TestClient(app,headers={"Authorization":f"Bearer {_token('merchant@demo.payguard.local','demo-merchant')}"})

def test_health_and_summary():
    assert client.get("/api/health").status_code==200
    assert client.get("/api/dashboard-summary").json()["total_transactions"] > 0

def test_predict_fraud_contract():
    response=client.post("/api/predict-fraud",json={"transaction_amount":50000,"is_new_device":True,"is_new_location":True,"previous_failed_count":4,"ip_risk_score":0.8})
    assert response.status_code==200
    result=response.json()
    assert 0 <= result["fraud_probability"] <= 1
    assert 0 <= result["risk_score"] <= 1
    assert result["risk_level"] == "High"
    assert result["recommended_action"] in {"Allow","Temporarily hold","Manual review"}
    assert result["reasons"]

def test_success_prediction_contract():
    response=client.post("/api/predict-payment-status",json={"transaction_amount":900,"payment_method":"UPI"})
    assert response.status_code==200
    result=response.json()
    assert result["predicted_status"] in {"successful","failed","pending"}
    assert abs(sum(result["status_probabilities"].values())-1) < .001

def test_prediction_is_saved_as_investigable_transaction():
    response=client.post("/api/predict-fraud",json={"transaction_amount":75000,"is_new_device":True,"is_new_location":True,"previous_failed_count":5,"ip_risk_score":0.9})
    assert response.status_code==200
    transaction_id=response.json()["transaction_id"]
    detail=client.get(f"/api/transactions/{transaction_id}")
    assert detail.status_code==200
    assert detail.json()["predictions"]
    alert=next((item for item in client.get("/api/alerts").json() if item["transaction_id"]==transaction_id),None)
    assert alert and alert["risk_level"]=="High" and alert["prediction_created_at"]
    assert client.get("/api/reports/transactions.csv").headers["content-type"].startswith("text/csv")
    pdf=client.get("/api/reports/summary.pdf")
    assert pdf.status_code==200 and pdf.content.startswith(b"%PDF")

def test_risk_settings_and_analyst_feedback():
    settings=admin.get("/api/settings/risk-thresholds").json()
    assert settings["medium_threshold"] < settings["high_threshold"]
    assert admin.put("/api/settings/risk-thresholds",json={"medium_threshold":0.8,"high_threshold":0.7}).status_code==422
    prediction=client.post("/api/predict-fraud",json={"transaction_amount":45000,"is_new_device":True,"previous_failed_count":4}).json()
    detail=client.get(f"/api/transactions/{prediction['transaction_id']}").json()
    prediction_id=detail["predictions"][0]["prediction_id"]
    feedback=client.post("/api/feedback",json={"prediction_id":prediction_id,"actual_result":"fraud","is_prediction_correct":True})
    assert feedback.status_code==200
    assert client.get("/api/feedback/summary").json()["reviewed_predictions"] > 0

def test_analytics_dimensions():
    assert client.get("/api/device-risk").status_code==200
    assert client.get("/api/location-risk").status_code==200
    assert "signals" in client.get("/api/monitoring/signals").json()

def test_auth_and_role_access():
    assert public.get("/api/dashboard-summary").status_code==401
    assert merchant.get("/api/dashboard-summary").status_code==200
    assert merchant.get("/api/alerts").status_code==200
    assert merchant.patch("/api/alerts/1",json={"alert_status":"resolved"}).status_code==403
    assert client.get("/api/alerts").status_code==200
    assert admin.get("/api/users").status_code==200
    assert client.get("/api/users").status_code==403
    assert merchant.get("/api/admin/models").status_code==403
    assert admin.get("/api/admin/models").status_code==200

def test_register_and_token_logout():
    email=f"user-{uuid.uuid4().hex}@example.test"
    registered=public.post("/api/auth/register",json={"name":"New merchant","email":email,"password":"strong-demo-pass"})
    assert registered.status_code==201
    login=public.post("/api/auth/login",json={"email":email,"password":"strong-demo-pass"})
    token=login.json()["access_token"]
    session=TestClient(app,headers={"Authorization":f"Bearer {token}"})
    assert session.get("/api/auth/me").status_code==200
    assert session.post("/api/auth/logout").status_code==200
    assert session.get("/api/auth/me").status_code==401

def test_password_reset_support_workflow():
    email=f"reset-{uuid.uuid4().hex}@example.test"
    assert public.post("/api/auth/register",json={"name":"Reset user","email":email,"password":"before-reset-pass"}).status_code==201
    request=public.post("/api/auth/password-reset/request",json={"email":email})
    assert request.status_code==200 and "administrator" in request.json()["message"]
    requests=admin.get("/api/admin/password-reset-requests").json()
    item=next(row for row in requests if row["email"]==email)
    resolved=admin.post(f"/api/admin/password-reset-requests/{item['reset_id']}/resolve",json={"temporary_password":"after-reset-pass"})
    assert resolved.status_code==200
    assert public.post("/api/auth/login",json={"email":email,"password":"before-reset-pass"}).status_code==401
    assert public.post("/api/auth/login",json={"email":email,"password":"after-reset-pass"}).status_code==200

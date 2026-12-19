"""PayGuard AI REST API. Demo data is synthetic and contains no real payment records."""
from pathlib import Path
import json
import io
from datetime import datetime, timezone
import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from src.data_generator import generate_transactions
from src.preprocessing import prepare_features
from src.anomaly_detection import score_anomaly
from src.explain_prediction import explain_prediction
from backend.database import connect, initialize

ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = ROOT / "models"
app = FastAPI(title="PayGuard AI", description="Synthetic-data payment risk monitoring and prediction API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
initialize()
# Seed demo analytics once. This is generated locally and is not actual customer data.
with connect() as db:
    if db.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] == 0:
        sample = generate_transactions(1500)
        sample[["transaction_id", "user_id", "merchant_id", "transaction_amount", "payment_method", "device_type", "location", "transaction_status", "is_fraud", "failure_reason", "created_at"]].to_sql("transactions", db, if_exists="append", index=False)

class TransactionInput(BaseModel):
    transaction_id: str | None = None
    transaction_amount: float = Field(gt=0, le=10_000_000)
    payment_method: str = "UPI"
    bank_category: str = "Other"
    device_type: str = "Android"
    operating_system: str = "Android"
    location: str = "Other"
    ip_risk_score: float = Field(default=0, ge=0, le=1)
    transaction_hour: int = Field(default=12, ge=0, le=23)
    is_new_device: bool = False
    is_new_location: bool = False
    previous_transaction_count: int = Field(default=0, ge=0)
    previous_failed_count: int = Field(default=0, ge=0)
    time_since_last_transaction: int = Field(default=0, ge=0)
    account_age_days: int = Field(default=365, ge=0)
    is_international: bool = False
    user_id: str = "DEMO_USER"
    merchant_id: str = "DEMO_MERCHANT"

class AlertUpdate(BaseModel):
    alert_status: str = Field(pattern="^(open|reviewing|resolved|false_positive)$")
    reviewed_by: str = "Analyst"
    review_comment: str = ""

class RiskSettings(BaseModel):
    medium_threshold: float = Field(ge=0, le=1)
    high_threshold: float = Field(ge=0, le=1)

class FeedbackInput(BaseModel):
    prediction_id: int = Field(gt=0)
    actual_result: str = Field(pattern="^(fraud|legitimate)$")
    is_prediction_correct: bool
    feedback_comment: str = ""

def _risk_thresholds():
    with connect() as db:
        values = {r["setting_key"]: float(r["setting_value"]) for r in db.execute("SELECT setting_key,setting_value FROM system_settings")}
    return values.get("medium_threshold", .31), values.get("high_threshold", .71)

def _model(name):
    path = MODEL_DIR / name
    return joblib.load(path) if path.exists() else None

def predict(tx: dict):
    fraud_model = _model("fraud_model.pkl")
    if fraud_model:
        probability = float(fraud_model.predict_proba(prepare_features(tx))[0, 1])
    else:
        # A transparent rule-based fallback keeps the API usable before model training.
        score = -4.0 + .00006 * tx.get("transaction_amount", 0) + 1.0 * bool(tx.get("is_new_device")) + 1.1 * bool(tx.get("is_new_location")) + .55 * tx.get("previous_failed_count", 0) + 2 * tx.get("ip_risk_score", 0) + .8 * bool(tx.get("is_international"))
        probability = 1 / (1 + __import__("math").exp(-score))
    medium_threshold, high_threshold = _risk_thresholds()
    level = "High" if probability >= high_threshold else "Medium" if probability >= medium_threshold else "Low"
    action = "Manual review" if level == "High" else "Temporarily hold" if level == "Medium" else "Allow"
    anomaly = score_anomaly(tx)
    reasons = explain_prediction(tx, probability)
    return {"transaction_id": tx.get("transaction_id") or "TX-CHECK", "fraud_probability": round(probability, 4), "risk_level": level, "anomaly_score": round(anomaly, 4), "recommended_action": action, "reasons": reasons, "model_version": "random-forest-v1" if fraud_model else "rules-fallback-v1"}

@app.get("/")
def root(): return {"name": "PayGuard AI", "docs": "/docs", "health": "/api/health", "notice": "Educational demo; data is synthetic."}
@app.get("/api/health")
def health(): return {"status": "ok", "fraud_model_loaded": (MODEL_DIR / "fraud_model.pkl").exists(), "success_model_loaded": (MODEL_DIR / "success_model.pkl").exists(), "data": "synthetic demo"}
@app.post("/api/predict-fraud")
def predict_fraud(payload: TransactionInput):
    tx = payload.model_dump()
    # Every check gets a persistent transaction identity so analysts can investigate it.
    tx["transaction_id"] = tx["transaction_id"] or f"TX-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}"
    result = predict(tx)
    with connect() as db:
        db.execute("INSERT INTO transactions (transaction_id,user_id,merchant_id,transaction_amount,payment_method,device_type,location,transaction_status,is_fraud,failure_reason,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)", (tx["transaction_id"], tx["user_id"], tx["merchant_id"], tx["transaction_amount"], tx["payment_method"], tx["device_type"], tx["location"], "pending", 0, "", datetime.now(timezone.utc).isoformat()))
        db.execute("INSERT INTO predictions (transaction_id,fraud_probability,risk_level,anomaly_score,recommended_action,model_version,reasons) VALUES (?,?,?,?,?,?,?)", (result["transaction_id"], result["fraud_probability"], result["risk_level"], result["anomaly_score"], result["recommended_action"], result["model_version"], json.dumps(result["reasons"])))
        if result["risk_level"] == "High": db.execute("INSERT INTO alerts (transaction_id,alert_type) VALUES (?,?)", (result["transaction_id"], "High fraud risk"))
    return result
@app.post("/api/predict-payment-status")
def predict_payment_status(payload: TransactionInput):
    tx = payload.model_dump(); model = _model("success_model.pkl")
    if model:
        probability = float(model.predict_proba(prepare_features(tx))[0, 1]); model_version = "random-forest-v1"
    else:
        failure = min(.85, .08 + .07 * tx["previous_failed_count"] + .08 * (tx["payment_method"] == "Net Banking") + .05 * (tx["device_type"] == "Android"))
        probability = 1 - failure; model_version = "rules-fallback-v1"
    return {"success_probability": round(probability, 4), "predicted_status": "successful" if probability >= .6 else "failed", "model_version": model_version}
@app.post("/api/detect-anomaly")
def detect_anomaly(payload: TransactionInput):
    tx=payload.model_dump(); score=score_anomaly(tx)
    return {"anomaly_score": round(score,4), "is_anomalous": score >= .65}
@app.get("/api/transactions")
def transactions(limit: int=Query(100, ge=1, le=1000), offset: int=Query(0, ge=0), status: str|None=None, payment_method: str|None=None, search: str|None=None):
    clauses=[]; args=[]
    if status: clauses.append("transaction_status=?"); args.append(status)
    if payment_method: clauses.append("payment_method=?"); args.append(payment_method)
    if search:
        clauses.append("(transaction_id LIKE ? OR user_id LIKE ? OR location LIKE ?)")
        args.extend([f"%{search}%"] * 3)
    query="SELECT * FROM transactions" + (" WHERE " + " AND ".join(clauses) if clauses else "")
    query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"; args.extend([limit,offset])
    with connect() as db: return [dict(r) for r in db.execute(query,args).fetchall()]
@app.get("/api/transactions/{transaction_id}")
def transaction_detail(transaction_id: str):
    with connect() as db:
        row=db.execute("SELECT * FROM transactions WHERE transaction_id=?",(transaction_id,)).fetchone()
        if not row: raise HTTPException(404,"Transaction not found")
        preds=db.execute("SELECT * FROM predictions WHERE transaction_id=? ORDER BY created_at DESC",(transaction_id,)).fetchall()
        return {"transaction":dict(row),"predictions":[dict(p) for p in preds]}
@app.post("/api/transactions")
def create_transaction(payload: TransactionInput):
    tx=payload.model_dump(); tx["transaction_id"] = tx["transaction_id"] or f"TX-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}"
    tx["created_at"]=datetime.now(timezone.utc).isoformat(); tx["transaction_status"]="pending"; tx["is_fraud"]=0; tx["failure_reason"]=""
    with connect() as db:
        db.execute("INSERT INTO transactions(transaction_id,user_id,merchant_id,transaction_amount,payment_method,device_type,location,transaction_status,is_fraud,failure_reason,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)", tuple(tx[k] for k in ["transaction_id","user_id","merchant_id","transaction_amount","payment_method","device_type","location","transaction_status","is_fraud","failure_reason","created_at"]))
    return tx
@app.get("/api/dashboard-summary")
def dashboard_summary():
    with connect() as db:
        total, amount, success, failed, fraud = db.execute("SELECT COUNT(*), COALESCE(SUM(transaction_amount),0), SUM(transaction_status='successful'), SUM(transaction_status='failed'), SUM(is_fraud=1) FROM transactions").fetchone()
        alerts=db.execute("SELECT COUNT(*) FROM alerts WHERE alert_status!='resolved'").fetchone()[0]
    return {"total_transactions":total,"total_amount":round(amount,2),"successful_payments":success or 0,"failed_payments":failed or 0,"fraud_count":fraud or 0,"open_alerts":alerts,"success_rate":round((success or 0)/total*100,2) if total else 0,"average_transaction_amount":round(amount/total,2) if total else 0}
@app.get("/api/fraud-trends")
def fraud_trends():
    with connect() as db:
        rows=db.execute("SELECT substr(created_at,1,10) day, COUNT(*) transactions, SUM(is_fraud) fraud_count FROM transactions GROUP BY day ORDER BY day").fetchall()
    return [dict(x) for x in rows]
@app.get("/api/payment-success-rate")
def payment_success_rate():
    with connect() as db:
        rows=db.execute("SELECT payment_method, COUNT(*) total, SUM(transaction_status='successful') successful, ROUND(100.0*SUM(transaction_status='successful')/COUNT(*),2) success_rate FROM transactions GROUP BY payment_method ORDER BY total DESC").fetchall()
    return [dict(x) for x in rows]
@app.get("/api/failure-reasons")
def failure_reasons():
    with connect() as db:
        rows=db.execute("SELECT COALESCE(NULLIF(failure_reason,''),'Unspecified') reason, COUNT(*) count FROM transactions WHERE transaction_status='failed' GROUP BY reason ORDER BY count DESC").fetchall()
    return [dict(x) for x in rows]
@app.get("/api/alerts")
def alerts(status: str|None=None):
    with connect() as db:
        q="SELECT a.*,t.user_id,t.transaction_amount,t.location FROM alerts a LEFT JOIN transactions t USING(transaction_id)"; args=[]
        if status: q += " WHERE a.alert_status=?"; args.append(status)
        q += " ORDER BY a.created_at DESC LIMIT 500"
        return [dict(x) for x in db.execute(q,args).fetchall()]
@app.patch("/api/alerts/{alert_id}")
def update_alert(alert_id: int, payload: AlertUpdate):
    with connect() as db:
        cursor=db.execute("UPDATE alerts SET alert_status=?,reviewed_by=?,review_comment=? WHERE alert_id=?",(payload.alert_status,payload.reviewed_by,payload.review_comment,alert_id))
        if cursor.rowcount == 0: raise HTTPException(404,"Alert not found")
        return dict(db.execute("SELECT * FROM alerts WHERE alert_id=?",(alert_id,)).fetchone())
@app.get("/api/reports/transactions.csv")
def download_transactions_report():
    with connect() as db:
        frame = pd.read_sql_query("SELECT * FROM transactions ORDER BY created_at DESC", db)
    output = io.StringIO()
    frame.to_csv(output, index=False)
    output.seek(0)
    return StreamingResponse(iter([output.getvalue()]), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=payguard_transactions.csv"})

@app.get("/api/payment-method-comparison")
def payment_method_comparison(): return payment_success_rate()

@app.get("/api/device-risk")
def device_risk():
    with connect() as db:
        rows=db.execute("SELECT device_type,COUNT(*) total,SUM(transaction_status='failed') failed,ROUND(100.0*SUM(transaction_status='failed')/COUNT(*),2) failure_rate,SUM(is_fraud) fraud_count FROM transactions GROUP BY device_type ORDER BY total DESC").fetchall()
    return [dict(x) for x in rows]

@app.get("/api/location-risk")
def location_risk():
    with connect() as db:
        rows=db.execute("SELECT location,COUNT(*) total,SUM(is_fraud) fraud_count,ROUND(100.0*SUM(is_fraud)/COUNT(*),2) fraud_rate FROM transactions GROUP BY location ORDER BY fraud_count DESC").fetchall()
    return [dict(x) for x in rows]

@app.get("/api/settings/risk-thresholds")
def get_risk_thresholds():
    medium, high = _risk_thresholds()
    return {"medium_threshold": medium, "high_threshold": high}

@app.put("/api/settings/risk-thresholds")
def update_risk_thresholds(payload: RiskSettings):
    if payload.medium_threshold >= payload.high_threshold:
        raise HTTPException(422, "Medium threshold must be lower than high threshold")
    with connect() as db:
        db.executemany("INSERT INTO system_settings(setting_key,setting_value) VALUES(?,?) ON CONFLICT(setting_key) DO UPDATE SET setting_value=excluded.setting_value", [("medium_threshold", str(payload.medium_threshold)), ("high_threshold", str(payload.high_threshold))])
    return get_risk_thresholds()

@app.post("/api/feedback")
def record_feedback(payload: FeedbackInput):
    with connect() as db:
        if not db.execute("SELECT 1 FROM predictions WHERE prediction_id=?", (payload.prediction_id,)).fetchone():
            raise HTTPException(404, "Prediction not found")
        cur=db.execute("INSERT INTO prediction_feedback(prediction_id,actual_result,is_prediction_correct,feedback_comment) VALUES(?,?,?,?)", (payload.prediction_id,payload.actual_result,int(payload.is_prediction_correct),payload.feedback_comment))
        return dict(db.execute("SELECT * FROM prediction_feedback WHERE feedback_id=?", (cur.lastrowid,)).fetchone())

@app.get("/api/feedback/summary")
def feedback_summary():
    with connect() as db:
        row=db.execute("SELECT COUNT(*) total, COALESCE(SUM(is_prediction_correct),0) correct FROM prediction_feedback").fetchone()
    return {"reviewed_predictions":row["total"],"correct_predictions":row["correct"],"accuracy_percent":round(100*row["correct"]/row["total"],2) if row["total"] else None}

"""PayGuard AI REST API. Demo data is synthetic and contains no real payment records."""
from pathlib import Path
import json
import io
import sqlite3
import uuid
import re
import os
from io import BytesIO
from datetime import datetime, timezone
import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException, Query, Request, BackgroundTasks
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.responses import JSONResponse
from pydantic import BaseModel, Field
from src.data_generator import generate_transactions
from src.preprocessing import prepare_features
from src.anomaly_detection import score_anomaly
from src.explain_prediction import explain_prediction
from backend.database import connect, initialize
from backend.auth import current_user, create_token, hash_password, verify_password, revoke_token

ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = Path(os.getenv("PAYGUARD_MODEL_DIR", str(ROOT / "models")))
app = FastAPI(title="PayGuard AI", description="Synthetic-data payment risk monitoring and prediction API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

@app.middleware("http")
async def require_demo_auth(request, call_next):
    path = request.url.path
    if request.method != "OPTIONS" and path.startswith("/api/") and path not in {"/api/health", "/api/auth/login", "/api/auth/register", "/api/auth/password-reset/request"}:
        try:
            user = current_user(request)
            request.state.user = user
            role = user["role"]
            if (path.startswith("/api/settings") or path.startswith("/api/users") or path.startswith("/api/admin")) and role != "admin":
                return JSONResponse({"detail": "Administrator role required"}, status_code=403)
            if path.startswith("/api/alerts") and request.method != "GET" and role not in {"risk_analyst", "admin"}:
                return JSONResponse({"detail": "Risk analyst role required"}, status_code=403)
            if path.startswith("/api/feedback") and role not in {"risk_analyst", "admin"}:
                return JSONResponse({"detail": "Risk analyst role required"}, status_code=403)
        except HTTPException as exc:
            return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
    return await call_next(request)

initialize()
# Seed demo analytics once. This is generated locally and is not actual customer data.
with connect() as db:
    if db.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] == 0:
        sample = generate_transactions(1500)
        sample[["transaction_id", "user_id", "merchant_id", "transaction_amount", "payment_method", "device_type", "location", "transaction_status", "is_fraud", "failure_reason", "created_at"]].to_sql("transactions", db, if_exists="append", index=False)

class LoginInput(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=1, max_length=256)

class PasswordResetRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)

class PasswordResetResolve(BaseModel):
    temporary_password: str = Field(min_length=10, max_length=256)

class RegistrationInput(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=10, max_length=256)

class UserStatusUpdate(BaseModel):
    is_active: bool

class AdminUserInput(RegistrationInput):
    role: str = Field(pattern="^(merchant|risk_analyst|admin)$")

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
    transactions_in_last_10_minutes: int = Field(default=0, ge=0)
    transactions_in_last_24_hours: int = Field(default=1, ge=0)
    amount_deviation_ratio: float = Field(default=1.0, ge=0, le=1000)
    device_account_count: int = Field(default=1, ge=1)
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

class TrainingRequest(BaseModel):
    model_name: str = Field(pattern="^(fraud|success|anomaly)$")
    records: int = Field(default=20_000, ge=1_000, le=50_000)

class FeedbackInput(BaseModel):
    prediction_id: int = Field(gt=0)
    actual_result: str = Field(pattern="^(fraud|legitimate)$")
    is_prediction_correct: bool
    feedback_comment: str = ""

def _validated_email(value: str) -> str:
    email=value.strip().lower()
    if len(email)>254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",email):
        raise HTTPException(422,"Enter a valid email address")
    return email

def _risk_thresholds():
    with connect() as db:
        values = {r["setting_key"]: float(r["setting_value"]) for r in db.execute("SELECT setting_key,setting_value FROM system_settings")}
    return values.get("medium_threshold", .31), values.get("high_threshold", .71)

def _enrich_transaction(tx: dict) -> dict:
    enriched = dict(tx)
    previous = int(enriched.get("previous_transaction_count", 0) or 0)
    failures = int(enriched.get("previous_failed_count", 0) or 0)
    if previous > 0:
        enriched["failure_ratio"] = failures / previous
    return enriched

def _model(name):
    path = MODEL_DIR / name
    return joblib.load(path) if path.exists() else None

def predict(tx: dict):
    tx = _enrich_transaction(tx)
    fraud_model = _model("fraud_model.pkl")
    if fraud_model:
        probability = float(fraud_model.predict_proba(prepare_features(tx))[0, 1])
    else:
        probability = 0.0
    # Combine model probability with a transparent rule score for conservative triage.
    # Keep the raw model probability separate; this composite score drives review bands.
    rule_logit = (-4.0 + .00006 * tx.get("transaction_amount", 0)
                  + 1.0 * bool(tx.get("is_new_device"))
                  + 1.1 * bool(tx.get("is_new_location"))
                  + .55 * tx.get("previous_failed_count", 0)
                  + .9 * min(tx.get("transactions_in_last_10_minutes", 0), 4)
                  + .45 * (tx.get("amount_deviation_ratio", 1) >= 5)
                  + 2 * tx.get("ip_risk_score", 0)
                  + .8 * bool(tx.get("is_international")))
    rule_score = 1 / (1 + __import__("math").exp(-rule_logit))
    risk_score = max(probability, rule_score)
    medium_threshold, high_threshold = _risk_thresholds()
    level = "High" if risk_score >= high_threshold else "Medium" if risk_score >= medium_threshold else "Low"
    action = "Manual review" if level == "High" else "Temporarily hold" if level == "Medium" else "Allow"
    anomaly = score_anomaly(tx)
    reasons = explain_prediction(tx, probability)
    return {"transaction_id": tx.get("transaction_id") or "TX-CHECK", "fraud_probability": round(probability, 4), "risk_score": round(risk_score, 4), "risk_level": level, "anomaly_score": round(anomaly, 4), "recommended_action": action, "reasons": reasons, "model_version": "random-forest+rules-v1" if fraud_model else "rules-fallback-v1"}

@app.post("/api/auth/login")
def login(payload: LoginInput):
    with connect() as db:
        row = db.execute("SELECT user_id,name,email,password_hash,role,is_active FROM users WHERE email=?", (payload.email.strip().lower(),)).fetchone()
    if not row or not row["is_active"] or not verify_password(payload.password, row["password_hash"]):
        raise HTTPException(401, "Email or password is incorrect")
    user = {key: row[key] for key in ("user_id", "name", "email", "role")}
    return {"access_token": create_token(row["user_id"]), "token_type": "bearer", "user": user}

@app.post("/api/auth/register", status_code=201)
def register(payload: RegistrationInput):
    email = _validated_email(payload.email)
    with connect() as db:
        try:
            cur = db.execute("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,'merchant')", (payload.name.strip(), email, hash_password(payload.password)))
        except sqlite3.IntegrityError:
            raise HTTPException(409, "An account with this email already exists")
        row = db.execute("SELECT user_id,name,email,role FROM users WHERE user_id=?", (cur.lastrowid,)).fetchone()
    return dict(row)

@app.post("/api/auth/password-reset/request")
def request_password_reset(payload: PasswordResetRequest):
    email = _validated_email(payload.email)
    with connect() as db:
        row = db.execute("SELECT user_id FROM users WHERE email=? AND is_active=1", (email,)).fetchone()
        db.execute("INSERT INTO password_reset_requests(email,user_id) VALUES(?,?)", (email, row["user_id"] if row else None))
    # Always return the same message so the endpoint does not reveal account existence.
    return {"message":"If this account exists, the reset request has been sent to the administrator."}

@app.get("/api/auth/me")
def who_am_i(request: Request):
    return current_user(request)

@app.post("/api/auth/logout")
def logout(request: Request):
    authorization = request.headers.get("Authorization", "")
    revoke_token(authorization[7:])
    return {"logged_out": True}

@app.get("/api/users")
def list_users():
    with connect() as db:
        return [dict(row) for row in db.execute("SELECT user_id,name,email,role,is_active,created_at FROM users ORDER BY created_at")]

@app.post("/api/users", status_code=201)
def create_user(payload: AdminUserInput):
    email = _validated_email(payload.email)
    with connect() as db:
        try:
            cur = db.execute("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,?)", (payload.name.strip(), email, hash_password(payload.password), payload.role))
        except sqlite3.IntegrityError:
            raise HTTPException(409, "An account with this email already exists")
        row = db.execute("SELECT user_id,name,email,role,is_active,created_at FROM users WHERE user_id=?", (cur.lastrowid,)).fetchone()
    return dict(row)

@app.patch("/api/users/{user_id}")
def set_user_status(user_id: int, payload: UserStatusUpdate, request: Request):
    current = current_user(request)
    if current["user_id"] == user_id and not payload.is_active:
        raise HTTPException(400, "You cannot deactivate your own account")
    with connect() as db:
        cur = db.execute("UPDATE users SET is_active=? WHERE user_id=?", (int(payload.is_active), user_id))
        if cur.rowcount == 0: raise HTTPException(404, "User not found")
        return dict(db.execute("SELECT user_id,name,email,role,is_active,created_at FROM users WHERE user_id=?", (user_id,)).fetchone())

@app.get("/api/admin/password-reset-requests")
def password_reset_requests():
    with connect() as db:
        return [dict(row) for row in db.execute("SELECT r.reset_id,r.email,r.status,r.created_at,r.resolved_at,r.resolved_by,u.name FROM password_reset_requests r LEFT JOIN users u ON u.user_id=r.user_id ORDER BY r.created_at DESC LIMIT 200")]

@app.post("/api/admin/password-reset-requests/{reset_id}/resolve")
def resolve_password_reset(reset_id: int, payload: PasswordResetResolve, request: Request):
    current=current_user(request)
    with connect() as db:
        row=db.execute("SELECT user_id,status FROM password_reset_requests WHERE reset_id=?",(reset_id,)).fetchone()
        if not row: raise HTTPException(404,"Reset request not found")
        if not row["user_id"]: raise HTTPException(404,"No active account matches this request")
        if row["status"] != "pending": raise HTTPException(409,"Reset request has already been resolved")
        db.execute("UPDATE users SET password_hash=? WHERE user_id=?",(hash_password(payload.temporary_password),row["user_id"]))
        db.execute("UPDATE password_reset_requests SET status='resolved',resolved_at=CURRENT_TIMESTAMP,resolved_by=? WHERE reset_id=?",(current["email"],reset_id))
        return dict(db.execute("SELECT reset_id,email,status,resolved_at,resolved_by FROM password_reset_requests WHERE reset_id=?",(reset_id,)).fetchone())

@app.get("/")
def root(): return {"name": "PayGuard AI", "docs": "/docs", "health": "/api/health", "notice": "Educational demo; data is synthetic."}
@app.get("/api/health")
def health(): return {"status": "ok", "fraud_model_loaded": (MODEL_DIR / "fraud_model.pkl").exists(), "success_model_loaded": (MODEL_DIR / "success_model.pkl").exists(), "anomaly_model_loaded": (MODEL_DIR / "anomaly_model.pkl").exists(), "data": "synthetic demo"}

@app.get("/api/admin/models")
def model_status():
    results=[]
    for name,filename in [("fraud","fraud_model.pkl"),("success","success_model.pkl"),("anomaly","anomaly_model.pkl")]:
        path=MODEL_DIR/filename
        results.append({"model_name":name,"trained":path.exists(),"artifact":filename if path.exists() else None,"size_bytes":path.stat().st_size if path.exists() else 0,"updated_at":datetime.fromtimestamp(path.stat().st_mtime,timezone.utc).isoformat() if path.exists() else None})
    return results

def _run_training_job(job_id: str, model_name: str, records: int):
    with connect() as db:
        db.execute("UPDATE model_training_jobs SET status='running',updated_at=CURRENT_TIMESTAMP WHERE job_id=?",(job_id,))
    try:
        if model_name == "fraud":
            from src.train_fraud_model import train
        elif model_name == "success":
            from src.train_success_model import train
        else:
            from src.train_anomaly_model import train
        train(records)
        with connect() as db:
            db.execute("UPDATE model_training_jobs SET status='completed',updated_at=CURRENT_TIMESTAMP WHERE job_id=?",(job_id,))
    except Exception as exc:
        with connect() as db:
            db.execute("UPDATE model_training_jobs SET status='failed',error_message=?,updated_at=CURRENT_TIMESTAMP WHERE job_id=?",(str(exc)[:1000],job_id))

@app.post("/api/admin/models/train",status_code=202)
def start_model_training(payload: TrainingRequest, background_tasks: BackgroundTasks):
    job_id=str(uuid.uuid4())
    with connect() as db:
        db.execute("INSERT INTO model_training_jobs(job_id,model_name,status,records) VALUES(?,?,'queued',?)",(job_id,payload.model_name,payload.records))
    background_tasks.add_task(_run_training_job,job_id,payload.model_name,payload.records)
    return {"job_id":job_id,"model_name":payload.model_name,"status":"queued","records":payload.records}

@app.get("/api/admin/models/jobs")
def model_training_jobs(limit: int=Query(20,ge=1,le=100)):
    with connect() as db:
        return [dict(row) for row in db.execute("SELECT * FROM model_training_jobs ORDER BY created_at DESC LIMIT ?",(limit,))]

@app.post("/api/predict-fraud")
def predict_fraud(payload: TransactionInput):
    tx = payload.model_dump()
    # Every check gets a persistent transaction identity so analysts can investigate it.
    tx["transaction_id"] = tx["transaction_id"] or f"TX-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}"
    result = predict(tx)
    with connect() as db:
        db.execute("INSERT INTO transactions (transaction_id,user_id,merchant_id,transaction_amount,payment_method,device_type,location,transaction_status,is_fraud,failure_reason,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)", (tx["transaction_id"], tx["user_id"], tx["merchant_id"], tx["transaction_amount"], tx["payment_method"], tx["device_type"], tx["location"], "pending", 0, "", datetime.now(timezone.utc).isoformat()))
        db.execute("INSERT INTO predictions (transaction_id,fraud_probability,risk_score,risk_level,anomaly_score,recommended_action,model_version,reasons) VALUES (?,?,?,?,?,?,?,?)", (result["transaction_id"], result["fraud_probability"], result["risk_score"], result["risk_level"], result["anomaly_score"], result["recommended_action"], result["model_version"], json.dumps(result["reasons"])))
        if result["risk_level"] == "High": db.execute("INSERT INTO alerts (transaction_id,alert_type) VALUES (?,?)", (result["transaction_id"], "High fraud risk"))
    return result
@app.post("/api/predict-payment-status")
def predict_payment_status(payload: TransactionInput):
    tx = _enrich_transaction(payload.model_dump()); model = _model("success_model.pkl")
    if model:
        raw = model.predict_proba(prepare_features(tx))[0]
        status_probabilities = {"successful":0.0,"failed":0.0,"pending":0.0}
        for label, value in zip(model.classes_, raw):
            name = str(label)
            if name in status_probabilities:
                status_probabilities[name] = float(value)
            elif name in {"0", "1"}:  # Backward compatibility with old binary demo artifacts.
                status_probabilities["successful" if name == "1" else "failed"] = float(value)
        total = sum(status_probabilities.values())
        status_probabilities = {key:value/total for key,value in status_probabilities.items()} if total else {"successful":1.0,"failed":0.0,"pending":0.0}
        model_version = "random-forest-v2"
    else:
        failure = min(.8, .05 + .06 * tx["previous_failed_count"] + .07 * (tx["payment_method"] == "Net Banking") + .04 * (tx["device_type"] == "Android"))
        pending = min(.25, .01 + .02 * (tx["transactions_in_last_10_minutes"] >= 4) + .02 * (tx["transaction_hour"] < 5))
        status_probabilities = {"successful":max(0.0,1-failure-pending),"failed":failure,"pending":pending}
        total=sum(status_probabilities.values())
        status_probabilities={key:value/total for key,value in status_probabilities.items()}
        model_version = "rules-fallback-v2"
    predicted_status=max(status_probabilities,key=status_probabilities.get)
    return {"success_probability":round(status_probabilities["successful"],4),"failure_probability":round(status_probabilities["failed"],4),"pending_probability":round(status_probabilities["pending"],4),"status_probabilities":{key:round(value,4) for key,value in status_probabilities.items()},"predicted_status":predicted_status,"model_version":model_version}
@app.post("/api/detect-anomaly")
def detect_anomaly(payload: TransactionInput):
    tx=_enrich_transaction(payload.model_dump()); score=score_anomaly(tx)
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
        rows=db.execute("SELECT date(created_at) day,COUNT(*) transactions,ROUND(COALESCE(SUM(transaction_amount),0),2) total_amount,SUM(is_fraud) fraud_count FROM transactions GROUP BY date(created_at) ORDER BY day").fetchall()
    return [dict(x) for x in rows]

@app.get("/api/monitoring/signals")
def monitoring_signals():
    """Compare the most recent day with the preceding week; emit advisory trend signals."""
    with connect() as db:
        current=db.execute("SELECT COUNT(*) total,COALESCE(SUM(is_fraud),0) fraud,SUM(transaction_status='failed') failed FROM transactions WHERE datetime(created_at)>=datetime('now','-24 hours')").fetchone()
        daily=db.execute("SELECT date(created_at) day,COUNT(*) total,COALESCE(SUM(is_fraud),0) fraud,SUM(transaction_status='failed') failed FROM transactions WHERE datetime(created_at)>=datetime('now','-8 days') AND datetime(created_at)<datetime('now','-24 hours') GROUP BY date(created_at)").fetchall()
    signals=[]
    if current["total"] >= 10 and daily:
        baseline_fraud=sum((row["fraud"] or 0)/row["total"] for row in daily)/len(daily)
        baseline_failure=sum((row["failed"] or 0)/row["total"] for row in daily)/len(daily)
        current_fraud=(current["fraud"] or 0)/current["total"]
        current_failure=(current["failed"] or 0)/current["total"]
        if current_fraud > max(baseline_fraud*1.5,baseline_fraud+.02):
            signals.append({"signal":"fraud_rate_spike","severity":"high","current_rate":round(current_fraud,4),"baseline_rate":round(baseline_fraud,4),"message":"Fraud rate is elevated compared with the previous-week daily average."})
        if current_failure > max(baseline_failure*1.5,baseline_failure+.05):
            signals.append({"signal":"payment_failure_spike","severity":"medium","current_rate":round(current_failure,4),"baseline_rate":round(baseline_failure,4),"message":"Payment failures are elevated compared with the previous-week daily average."})
    return {"window_hours":24,"minimum_sample_size":10,"signals":signals}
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
        q="SELECT a.*,t.user_id,t.transaction_amount,t.location,p.fraud_probability,p.risk_score,p.risk_level,p.created_at AS prediction_created_at FROM alerts a LEFT JOIN transactions t USING(transaction_id) LEFT JOIN predictions p ON p.prediction_id=(SELECT MAX(p2.prediction_id) FROM predictions p2 WHERE p2.transaction_id=a.transaction_id)"; args=[]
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

@app.get("/api/reports/summary.pdf")
def download_summary_pdf():
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    with connect() as db:
        summary = db.execute("SELECT COUNT(*) total,COALESCE(SUM(transaction_amount),0) volume,SUM(transaction_status='successful') successful,SUM(transaction_status='failed') failed,SUM(is_fraud=1) fraud FROM transactions").fetchone()
        methods = db.execute("SELECT payment_method,COUNT(*) total,ROUND(100.0*SUM(transaction_status='successful')/COUNT(*),1) rate FROM transactions GROUP BY payment_method ORDER BY total DESC").fetchall()
        reasons = db.execute("SELECT COALESCE(NULLIF(failure_reason,''),'Unspecified') reason,COUNT(*) count FROM transactions WHERE transaction_status='failed' GROUP BY reason ORDER BY count DESC LIMIT 6").fetchall()
        alerts_count = db.execute("SELECT COUNT(*) FROM alerts WHERE alert_status IN ('open','reviewing')").fetchone()[0]
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=.65*inch, leftMargin=.65*inch, topMargin=.6*inch, bottomMargin=.6*inch)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="MutedSmall", parent=styles["BodyText"], textColor=colors.HexColor("#607080"), fontSize=9, alignment=TA_LEFT))
    story = [Paragraph("PayGuard AI · Merchant risk summary", styles["Title"]), Paragraph(f"Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} · Synthetic educational data", styles["MutedSmall"]), Spacer(1, 16)]
    kpis = [["Transactions", "Payment volume", "Successful", "Failed", "Fraud events", "Open alerts"], [f"{summary['total']:,}", f"INR {summary['volume']:,.0f}", f"{summary['successful'] or 0:,}", f"{summary['failed'] or 0:,}", f"{summary['fraud'] or 0:,}", str(alerts_count)]]
    table = Table(kpis, repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#153545")),("TEXTCOLOR",(0,0),(-1,0),colors.white),("BACKGROUND",(0,1),(-1,1),colors.HexColor("#eef4f6")),("GRID",(0,0),(-1,-1),.4,colors.HexColor("#cad5db")),("ALIGN",(0,0),(-1,-1),"CENTER"),("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),("FONTSIZE",(0,0),(-1,-1),8),("TOPPADDING",(0,0),(-1,-1),8),("BOTTOMPADDING",(0,0),(-1,-1),8)]))
    story.extend([table, Spacer(1,18), Paragraph("Payment method performance",styles["Heading2"])])
    method_data=[["Payment method","Transactions","Success rate"]]+[[r["payment_method"],str(r["total"]),f"{r['rate'] or 0}%"] for r in methods]
    method_table=Table(method_data, colWidths=[3*inch,1.5*inch,1.5*inch], repeatRows=1)
    method_table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#153545")),("TEXTCOLOR",(0,0),(-1,0),colors.white),("GRID",(0,0),(-1,-1),.4,colors.HexColor("#cad5db")),("FONTSIZE",(0,0),(-1,-1),9),("TOPPADDING",(0,0),(-1,-1),7),("BOTTOMPADDING",(0,0),(-1,-1),7)]))
    story.extend([method_table, Spacer(1,18), Paragraph("Leading failure reasons",styles["Heading2"])])
    reason_data=[["Reason","Count"]]+[[r["reason"],str(r["count"])] for r in reasons]
    reason_table=Table(reason_data,colWidths=[4.5*inch,1.5*inch],repeatRows=1)
    reason_table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#153545")),("TEXTCOLOR",(0,0),(-1,0),colors.white),("GRID",(0,0),(-1,-1),.4,colors.HexColor("#cad5db")),("FONTSIZE",(0,0),(-1,-1),9),("TOPPADDING",(0,0),(-1,-1),7),("BOTTOMPADDING",(0,0),(-1,-1),7)]))
    story.extend([reason_table,Spacer(1,18),Paragraph("For educational demonstration only. Synthetic records and model scores are not validated for real payment or fraud decisions. This report is not a production financial statement.",styles["MutedSmall"])])
    doc.build(story)
    buffer.seek(0)
    return StreamingResponse(buffer,media_type="application/pdf",headers={"Content-Disposition":"attachment; filename=payguard_summary.pdf"})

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

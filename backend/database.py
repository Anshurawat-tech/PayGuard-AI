"""SQLite persistence for demo transactions, predictions, and review alerts."""
import os
import sqlite3
from pathlib import Path

DB_PATH = Path(os.getenv("PAYGUARD_DB_PATH", str(Path(__file__).resolve().parents[1] / "data" / "payguard.db")))

def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def initialize():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS password_reset_requests (
          reset_id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL, user_id INTEGER,
          status TEXT NOT NULL DEFAULT 'pending', created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          resolved_at TEXT DEFAULT '', resolved_by TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS users (
          user_id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
          password_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'merchant',
          is_active INTEGER NOT NULL DEFAULT 1, created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS transactions (
          transaction_id TEXT PRIMARY KEY, user_id TEXT, merchant_id TEXT, transaction_amount REAL,
          payment_method TEXT, device_type TEXT, location TEXT, transaction_status TEXT,
          is_fraud INTEGER DEFAULT 0, failure_reason TEXT DEFAULT '', created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS predictions (
          prediction_id INTEGER PRIMARY KEY AUTOINCREMENT, transaction_id TEXT, fraud_probability REAL,
          risk_score REAL DEFAULT 0, risk_level TEXT, anomaly_score REAL, recommended_action TEXT, model_version TEXT,
          reasons TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS alerts (
          alert_id INTEGER PRIMARY KEY AUTOINCREMENT, transaction_id TEXT, alert_type TEXT,
          alert_status TEXT DEFAULT 'open', reviewed_by TEXT DEFAULT '', review_comment TEXT DEFAULT '',
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS prediction_feedback (
          feedback_id INTEGER PRIMARY KEY AUTOINCREMENT, prediction_id INTEGER NOT NULL,
          actual_result TEXT NOT NULL, is_prediction_correct INTEGER NOT NULL,
          feedback_comment TEXT DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS revoked_tokens (
          token_hash TEXT PRIMARY KEY, revoked_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS model_training_jobs (
          job_id TEXT PRIMARY KEY, model_name TEXT NOT NULL, status TEXT NOT NULL,
          records INTEGER NOT NULL, error_message TEXT DEFAULT '',
          created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS system_settings (
          setting_key TEXT PRIMARY KEY, setting_value TEXT NOT NULL
        );
        INSERT OR IGNORE INTO system_settings(setting_key, setting_value) VALUES
          ('medium_threshold', '0.31'), ('high_threshold', '0.71');
        """)
        # Convenient disposable credentials for the synthetic local demo only.
        prediction_columns = {row[1] for row in db.execute("PRAGMA table_info(predictions)")}
        if "risk_score" not in prediction_columns:
            db.execute("ALTER TABLE predictions ADD COLUMN risk_score REAL DEFAULT 0")
        from backend.auth import hash_password
        for name, email, password, role in [
            ("Demo Merchant", "merchant@demo.payguard.local", "demo-merchant", "merchant"),
            ("Demo Administrator", "admin@demo.payguard.local", "demo-admin", "admin"),
            ("Demo Risk Analyst", "analyst@demo.payguard.local", "demo-analyst", "risk_analyst"),
        ]:
            if not db.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
                db.execute("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,?)", (name, email, hash_password(password), role))

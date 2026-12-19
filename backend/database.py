"""SQLite persistence for demo transactions, predictions, and review alerts."""
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "payguard.db"

def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def initialize():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS transactions (
          transaction_id TEXT PRIMARY KEY, user_id TEXT, merchant_id TEXT, transaction_amount REAL,
          payment_method TEXT, device_type TEXT, location TEXT, transaction_status TEXT,
          is_fraud INTEGER DEFAULT 0, failure_reason TEXT DEFAULT '', created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS predictions (
          prediction_id INTEGER PRIMARY KEY AUTOINCREMENT, transaction_id TEXT, fraud_probability REAL,
          risk_level TEXT, anomaly_score REAL, recommended_action TEXT, model_version TEXT,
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
        CREATE TABLE IF NOT EXISTS system_settings (
          setting_key TEXT PRIMARY KEY, setting_value TEXT NOT NULL
        );
        INSERT OR IGNORE INTO system_settings(setting_key, setting_value) VALUES
          ('medium_threshold', '0.31'), ('high_threshold', '0.71');
        """)

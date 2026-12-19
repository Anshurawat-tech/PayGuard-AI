"""Small stdlib-only password and signed bearer-token helpers for the demo API."""
from __future__ import annotations
import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from fastapi import HTTPException, Request
from backend.database import connect

_DEV_SECRET = "payguard-local-development-secret-change-me"

def _secret() -> bytes:
    return os.getenv("PAYGUARD_SECRET_KEY", _DEV_SECRET).encode()

def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 240_000)
    return base64.urlsafe_b64encode(salt + digest).decode()

def verify_password(password: str, encoded: str) -> bool:
    try:
        raw = base64.urlsafe_b64decode(encoded.encode())
        salt, expected = raw[:16], raw[16:]
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 240_000)
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False

def create_token(user_id: int, hours: int = 12) -> str:
    payload = base64.urlsafe_b64encode(json.dumps({"sub": user_id, "exp": int(time.time()) + hours * 3600}, separators=(",", ":")).encode()).decode().rstrip("=")
    signature = hmac.new(_secret(), payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}.{signature}"

def revoke_token(token: str) -> None:
    digest = hashlib.sha256(token.encode()).hexdigest()
    with connect() as db:
        db.execute("INSERT OR IGNORE INTO revoked_tokens(token_hash) VALUES(?)", (digest,))

def decode_token(token: str) -> int:
    try:
        payload, signature = token.split(".", 1)
        expected = hmac.new(_secret(), payload.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected): raise ValueError("signature")
        raw = base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))
        data = json.loads(raw)
        if int(data["exp"]) <= int(time.time()): raise ValueError("expired")
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        with connect() as db:
            if db.execute("SELECT 1 FROM revoked_tokens WHERE token_hash=?", (token_hash,)).fetchone(): raise ValueError("revoked")
        return int(data["sub"])
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        raise HTTPException(status_code=401, detail="Invalid or expired access token")

def current_user(request: Request) -> dict:
    authorization = request.headers.get("Authorization", "")
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Bearer access token required")
    user_id = decode_token(authorization[7:])
    with connect() as db:
        row = db.execute("SELECT user_id,name,email,role,is_active FROM users WHERE user_id=?", (user_id,)).fetchone()
    if not row or not row["is_active"]:
        raise HTTPException(status_code=401, detail="Account is unavailable")
    return dict(row)

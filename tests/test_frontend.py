"""Streamlit page smoke tests with a stubbed API so CI needs no server."""
from pathlib import Path
from streamlit.testing.v1 import AppTest
import requests

APP_PATH=Path(__file__).resolve().parents[1]/"frontend"/"app.py"


class FakeResponse:
    def __init__(self, data=None, content_type="application/json", content=b""):
        self._data = data
        self.headers = {"content-type": content_type}
        self.content = content
        self.status_code = 200

    def raise_for_status(self):
        return None

    def json(self):
        return self._data


def _fake_request(method, url, **kwargs):
    path = url.split("8000", 1)[-1]
    if path == "/api/health":
        return FakeResponse({"status":"ok","fraud_model_loaded":False})
    if path == "/api/auth/me":
        return FakeResponse({"user_id":1,"name":"Demo","email":"demo@example.test","role":"admin","is_active":1})
    if path == "/api/dashboard-summary":
        return FakeResponse({"total_transactions":0,"successful_payments":0,"failed_payments":0,"fraud_count":0,"open_alerts":0,"success_rate":0,"total_amount":0,"average_transaction_amount":0})
    if path == "/api/monitoring/signals": return FakeResponse({"signals":[]})
    if path == "/api/fraud-trends": return FakeResponse([])
    if path == "/api/payment-success-rate": return FakeResponse([])
    if path == "/api/transactions" or path.startswith("/api/transactions?"): return FakeResponse([])
    if path == "/api/failure-reasons" or path == "/api/device-risk" or path == "/api/location-risk": return FakeResponse([])
    if path.startswith("/api/alerts"): return FakeResponse([])
    if path == "/api/settings/risk-thresholds": return FakeResponse({"medium_threshold":.31,"high_threshold":.71})
    if path == "/api/feedback/summary": return FakeResponse({"reviewed_predictions":0,"correct_predictions":0,"accuracy_percent":None})
    if path == "/api/admin/models": return FakeResponse([])
    if path == "/api/admin/models/jobs": return FakeResponse([])
    if path == "/api/users": return FakeResponse([])
    if path == "/api/admin/password-reset-requests": return FakeResponse([])
    if path == "/api/reports/summary.pdf": return FakeResponse(content_type="application/pdf",content=b"%PDF-demo")
    return FakeResponse([])


def test_login_and_reset_tabs_render(monkeypatch):
    monkeypatch.setattr(requests, "request", _fake_request)
    app = AppTest.from_file(APP_PATH, default_timeout=30).run()
    assert not app.exception
    assert [tab.label for tab in app.tabs] == ["Sign in", "Create merchant account", "Password reset"]
    assert "Request password reset" in [button.label for button in app.button]


def test_all_role_pages_render_without_exceptions(monkeypatch):
    monkeypatch.setattr(requests, "request", _fake_request)
    for role, pages in [("merchant",["Dashboard","Transaction checker","Fraud alerts","Analytics","Reports"]),("risk_analyst",["Fraud alerts"]),("admin",["Settings","User management"])]:
        app = AppTest.from_file(APP_PATH, default_timeout=30)
        app.session_state["access_token"] = "test-token"
        app.session_state["user"] = {"user_id":1,"name":"Demo","email":"demo@example.test","role":role}
        for page in pages:
            app.run()
            app = app.radio[0].set_value(page).run()
            assert not app.exception, f"{role} page {page}: {[e.message for e in app.exception]}"

"""
PL-763 Regression Tests: Android Mobile API Readiness (Capacitor CORS + Optional MOBILE_API_TOKEN Guard).
"""

from fastapi.testclient import TestClient

from backend.config import settings
from backend.main import app


client = TestClient(app)


def test_tc_763_01_capacitor_android_origins_in_cors_whitelist():
    """Capacitor Android WebView origins (http/https/capacitor://localhost) are whitelisted."""
    for origin in ("http://localhost", "https://localhost", "capacitor://localhost"):
        assert origin in settings.ALLOWED_ORIGINS

    resp = client.options(
        "/api/health",
        headers={
            "Origin": "http://localhost",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "X-Prism-Token",
        },
    )
    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-origin") == "http://localhost"


def test_tc_763_02_optional_mobile_api_token_guard(monkeypatch):
    """When MOBILE_API_TOKEN is configured, /api/health stays open while /api/* requires valid token."""
    # Default empty token -> open access
    monkeypatch.setattr(settings, "MOBILE_API_TOKEN", "")
    r_open = client.get("/api/too-busy/regime?use_live=false")
    assert r_open.status_code == 200

    # Configure token -> health stays 200, missing/bad token gets 401, valid header gets 200
    monkeypatch.setattr(settings, "MOBILE_API_TOKEN", "secret-pixel-token-123")
    assert client.get("/api/health").status_code == 200

    r_missing = client.get("/api/too-busy/regime?use_live=false")
    assert r_missing.status_code == 401

    r_bad = client.get("/api/too-busy/regime?use_live=false", headers={"X-Prism-Token": "wrong"})
    assert r_bad.status_code == 401

    r_header = client.get(
        "/api/too-busy/regime?use_live=false",
        headers={"X-Prism-Token": "secret-pixel-token-123"},
    )
    assert r_header.status_code == 200

    r_bearer = client.get(
        "/api/too-busy/regime?use_live=false",
        headers={"Authorization": "Bearer secret-pixel-token-123"},
    )
    assert r_bearer.status_code == 200

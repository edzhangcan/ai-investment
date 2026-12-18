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


def test_tc_763_03_static_mobile_pwa_hosting(tmp_path, monkeypatch):
    """_mount_static_mobile_pwa serves standalone PWA assets without interfering with /api/* routes."""
    from fastapi import FastAPI
    from backend.main import _mount_static_mobile_pwa

    (tmp_path / "index.html").write_text("<html><body>Prism Loop PWA</body></html>", encoding="utf-8")
    (tmp_path / "manifest.webmanifest").write_text('{"name":"Prism Loop"}', encoding="utf-8")
    (tmp_path / "sw.js").write_text("// sw", encoding="utf-8")
    (tmp_path / "icons").mkdir()
    (tmp_path / "icons" / "icon-192.png").write_bytes(b"\x89PNG\r\n\x1a\n")

    test_app = FastAPI()

    @test_app.get("/api/health")
    def _health():
        return {"status": "ok"}

    monkeypatch.setenv("STATIC_MOBILE_DIR", str(tmp_path))
    _mount_static_mobile_pwa(test_app)
    tc = TestClient(test_app)

    assert tc.get("/api/health").json() == {"status": "ok"}
    assert tc.get("/api/nonexistent").status_code == 404
    r_root = tc.get("/")
    assert r_root.status_code == 200 and "Prism Loop PWA" in r_root.text
    r_man = tc.get("/manifest.webmanifest")
    assert r_man.status_code == 200
    assert "manifest+json" in (r_man.headers.get("content-type") or "")
    assert tc.get("/sw.js").status_code == 200
    assert tc.get("/icons/icon-192.png").status_code == 200


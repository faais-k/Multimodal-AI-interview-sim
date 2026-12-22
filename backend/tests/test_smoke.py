import pytest


def test_health_check(client):
    """Verify health endpoint works."""
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_root_endpoint(client):
    """Verify root endpoint works."""
    response = client.get("/")
    assert response.status_code == 200
    assert "Ascent" in response.json()["message"]


def test_create_session(client):
    """Verify we can create a session."""
    response = client.post("/api/session/create")
    assert response.status_code == 200
    data = response.json()
    assert "session_id" in data


def test_cors_origins_resolution(monkeypatch):
    """Verify CORS defaults exclude wildcard and support CORS_ORIGINS / ALLOWED_ORIGINS."""
    from backend.app.main import get_cors_origins

    # Default: safe local Vite dev origins only (no wildcard "*")
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    monkeypatch.delenv("ALLOWED_ORIGINS", raising=False)
    origins, regex = get_cors_origins()
    assert "*" not in origins
    assert "http://localhost:5173" in origins
    assert "http://127.0.0.1:5173" in origins
    assert regex is None

    # Explicit CORS_ORIGINS override takes precedence
    monkeypatch.setenv("CORS_ORIGINS", "https://custom.example.com, https://another.app")
    origins, regex = get_cors_origins()
    assert origins == ["https://custom.example.com", "https://another.app"]
    assert regex is None

    # Legacy ALLOWED_ORIGINS override remains supported
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    monkeypatch.setenv("ALLOWED_ORIGINS", "https://legacy.example.com")
    origins, regex = get_cors_origins()
    assert origins == ["https://legacy.example.com"]
    assert regex is None


def test_cors_blocks_untrusted_origin(client):
    """An untrusted Origin header must not receive Access-Control-Allow-Origin."""
    response = client.get("/api/health", headers={"Origin": "https://evil.example"})
    assert response.status_code == 200
    assert "access-control-allow-origin" not in {k.lower() for k in response.headers.keys()}


def test_cors_allows_configured_local_origin(client):
    """The default Vite dev origin receives matching ACAO without wildcard or credentials."""
    response = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert response.headers.get("access-control-allow-credentials") != "true"


def test_lifespan_startup_handles_included_routers(monkeypatch):
    """Regression: FastAPI 0.168+ stores _IncludedRouter without .path in app.routes."""
    from fastapi.testclient import TestClient

    import backend.app.api.routes.cleanup as cleanup_mod
    import backend.app.main as main_mod

    async def _noop_async(*args, **kwargs):
        return None

    async def _noop_cleanup(*args, **kwargs):
        return {"deleted": 0, "skipped": 0}

    monkeypatch.setattr(main_mod, "load_models", lambda: None)
    monkeypatch.setattr(main_mod, "connect_db", _noop_async)
    monkeypatch.setattr(main_mod, "disconnect_db", _noop_async)
    monkeypatch.setattr(main_mod, "init_firebase", lambda: None)
    monkeypatch.setattr(cleanup_mod, "cleanup_old_sessions", _noop_cleanup)

    with TestClient(main_mod.app) as lifespan_client:
        res = lifespan_client.get("/api/health")
        assert res.status_code == 200
        assert res.json()["status"] == "ok"

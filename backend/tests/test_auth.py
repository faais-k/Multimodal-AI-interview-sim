"""Mocked Firebase authentication unit tests including fail-closed behavior (IS-10)."""

from unittest.mock import patch

import pytest
from fastapi import Depends, FastAPI
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.testclient import TestClient

from backend.app.core import auth as auth_mod


def _make_auth_client() -> TestClient:
    mini = FastAPI()

    @mini.get("/protected")
    async def protected(user: dict = Depends(auth_mod.get_current_user)):
        return {"uid": user["uid"], "email": user["email"]}

    @mini.get("/optional")
    async def optional(user=Depends(auth_mod.get_optional_user)):
        return {"user": user}

    return TestClient(mini)


def test_get_current_user_fails_closed_when_unconfigured(monkeypatch):
    monkeypatch.setattr(auth_mod.firebase_admin, "_apps", {})
    c = _make_auth_client()
    res = c.get("/protected", headers={"Authorization": "Bearer any-token"})
    assert res.status_code == 503
    assert "firebase" in res.json()["detail"].lower()


def test_get_current_user_missing_header_rejected():
    c = _make_auth_client()
    res = c.get("/protected")
    assert res.status_code in (401, 403)


def test_get_current_user_valid_token(monkeypatch):
    monkeypatch.setattr(auth_mod.firebase_admin, "_apps", {"default": object()})
    decoded = {"uid": "u-123", "email": "user@example.com", "name": "Test User"}
    with patch.object(auth_mod.auth, "verify_id_token", return_value=decoded):
        c = _make_auth_client()
        res = c.get("/protected", headers={"Authorization": "Bearer good-token"})
    assert res.status_code == 200
    assert res.json() == {"uid": "u-123", "email": "user@example.com"}


@pytest.mark.parametrize(
    "exc",
    [ValueError("Token expired"), RuntimeError("Malformed JWT")],
)
def test_get_current_user_rejects_expired_and_malformed_tokens(monkeypatch, exc):
    monkeypatch.setattr(auth_mod.firebase_admin, "_apps", {"default": object()})
    with patch.object(auth_mod.auth, "verify_id_token", side_effect=exc):
        c = _make_auth_client()
        res = c.get("/protected", headers={"Authorization": "Bearer bad-token"})
    assert res.status_code == 401
    assert res.headers.get("www-authenticate") == "Bearer"


def test_get_optional_user_modes(monkeypatch):
    c = _make_auth_client()

    # Unconfigured Firebase -> guest (None)
    monkeypatch.setattr(auth_mod.firebase_admin, "_apps", {})
    assert c.get("/optional", headers={"Authorization": "Bearer x"}).json() == {"user": None}

    # Configured: missing / blank / bad / valid
    monkeypatch.setattr(auth_mod.firebase_admin, "_apps", {"default": object()})
    assert c.get("/optional").json() == {"user": None}
    assert c.get("/optional", headers={"Authorization": "Bearer   "}).json() == {"user": None}

    with patch.object(auth_mod.auth, "verify_id_token", side_effect=ValueError("expired")):
        assert c.get("/optional", headers={"Authorization": "Bearer expired"}).json() == {"user": None}

    with patch.object(
        auth_mod.auth,
        "verify_id_token",
        return_value={"uid": "u-9", "email": "g@example.com", "name": "Guest"},
    ):
        assert c.get("/optional", headers={"Authorization": "Bearer ok"}).json() == {
            "user": {"uid": "u-9", "email": "g@example.com", "name": "Guest"}
        }

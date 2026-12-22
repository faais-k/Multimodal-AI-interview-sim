"""Rate-limit configurability and 429 tests (IS-12)."""

import uuid

import pytest

from backend.app.core import rate_limit as rl_mod


@pytest.fixture(autouse=True)
def _reset_rate_limit_state():
    rl_mod._request_counts.clear()
    rl_mod._rate_lock = None
    yield
    rl_mod._request_counts.clear()
    rl_mod._rate_lock = None


def test_get_rate_limit_int_defaults_and_bounds(monkeypatch):
    monkeypatch.delenv("TEST_LIMIT", raising=False)
    assert rl_mod.get_rate_limit_int("TEST_LIMIT", 10) == 10
    monkeypatch.setenv("TEST_LIMIT", "3")
    assert rl_mod.get_rate_limit_int("TEST_LIMIT", 10) == 3
    monkeypatch.setenv("TEST_LIMIT", "invalid")
    assert rl_mod.get_rate_limit_int("TEST_LIMIT", 10) == 10
    monkeypatch.setenv("TEST_LIMIT", "0")
    assert rl_mod.get_rate_limit_int("TEST_LIMIT", 10) == 1


def test_session_create_returns_429_when_configured_limit_exceeded(client, monkeypatch):
    monkeypatch.setenv("SESSION_CREATE_RATE_LIMIT", "2")
    monkeypatch.setenv("SESSION_CREATE_RATE_WINDOW_SECONDS", "60")
    assert client.post("/api/session/create").status_code == 200
    assert client.post("/api/session/create").status_code == 200
    res = client.post("/api/session/create")
    assert res.status_code == 429
    assert "too many" in res.json()["detail"].lower()


def test_score_text_returns_429_when_configured_limit_exceeded(client, monkeypatch):
    sid = str(uuid.uuid4())
    monkeypatch.setenv("SCORE_TEXT_RATE_LIMIT", "1")
    monkeypatch.setenv("SCORE_TEXT_RATE_WINDOW_SECONDS", "60")
    payload = {
        "session_id": sid,
        "question_id": "q1",
        "answer_text": "PostgreSQL B-Tree indexes keep sorted keys for fast range lookups.",
    }
    first = client.post("/api/score/text", json=payload)
    # First request passes rate limit (fails later with 404 because resume isn't parsed)
    assert first.status_code == 404
    second = client.post("/api/score/text", json=payload)
    assert second.status_code == 429

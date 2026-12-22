"""Session cleanup retention and storage-root containment tests (IS-11)."""

import os
import time
from pathlib import Path

import pytest

from backend.app.api.routes import cleanup as cleanup_mod


def _age_path(p: Path, hours_ago: int) -> None:
    ts = time.time() - hours_ago * 3600
    os.utime(p, (ts, ts))


def test_session_retention_hours_env_and_fallback(monkeypatch):
    monkeypatch.delenv("SESSION_RETENTION_HOURS", raising=False)
    assert cleanup_mod.get_session_retention_hours() == 48
    monkeypatch.setenv("SESSION_RETENTION_HOURS", "12")
    assert cleanup_mod.get_session_retention_hours() == 12
    monkeypatch.setenv("SESSION_RETENTION_HOURS", "bad")
    assert cleanup_mod.get_session_retention_hours() == 48
    monkeypatch.setenv("SESSION_RETENTION_HOURS", "0")
    assert cleanup_mod.get_session_retention_hours() == 1


def test_is_within_storage_root_blocks_root_and_parent(tmp_path):
    root = tmp_path / "storage"
    child = root / "sess-1"
    sibling = tmp_path / "outside"
    child.mkdir(parents=True)
    sibling.mkdir(parents=True)
    assert cleanup_mod._is_within_storage_root(child, root) is True
    assert cleanup_mod._is_within_storage_root(root, root) is False
    assert cleanup_mod._is_within_storage_root(sibling, root) is False
    assert cleanup_mod._is_within_storage_root(root / ".." / "outside", root) is False


@pytest.mark.asyncio
async def test_cleanup_deletes_only_old_completed_or_abandoned_within_root(tmp_path, monkeypatch):
    storage = tmp_path / "storage"
    storage.mkdir()
    outside = tmp_path / "outside_keep"
    outside.mkdir()
    (outside / "sentinel.txt").write_text("keep", encoding="utf-8")

    # Old abandoned (delete)
    abandoned = storage / "old-abandoned"
    abandoned.mkdir()
    _age_path(abandoned, 72)

    # Old completed (delete)
    completed = storage / "old-completed"
    completed.mkdir()
    state_c = completed / "interview_state.json"
    state_c.write_text("{}", encoding="utf-8")
    (completed / "final_decision.json").write_text("{}", encoding="utf-8")
    _age_path(state_c, 72)

    # Old in-progress (skip)
    in_progress = storage / "old-in-progress"
    in_progress.mkdir()
    state_p = in_progress / "interview_state.json"
    state_p.write_text("{}", encoding="utf-8")
    _age_path(state_p, 72)

    # Recent abandoned (keep)
    recent = storage / "recent"
    recent.mkdir()

    monkeypatch.setenv("SESSION_RETENTION_HOURS", "24")
    monkeypatch.setattr(cleanup_mod, "get_storage_dir", lambda: storage)
    result = await cleanup_mod._cleanup_internal()

    assert result["retention_hours"] == 24
    assert result["deleted"] == 2
    assert result["skipped"] == 1
    assert not abandoned.exists()
    assert not completed.exists()
    assert in_progress.exists()
    assert recent.exists()
    assert (outside / "sentinel.txt").exists()


def test_cleanup_http_endpoint_auth_guards(client, monkeypatch):
    monkeypatch.setattr(cleanup_mod, "CLEANUP_SECRET", "")
    assert client.post("/api/admin/cleanup").status_code == 503

    monkeypatch.setattr(cleanup_mod, "CLEANUP_SECRET", "s3cr3t")
    assert client.post("/api/admin/cleanup", headers={"X-Cleanup-Secret": "wrong"}).status_code == 403

"""
Session storage cleanup endpoint.

Deletes session directories that are:
  - Older than max_age_hours (default 48h), AND
  - Either completed (final_decision.json exists) OR abandoned (no interview_state.json)

Never deletes in-progress sessions (interview_state.json exists but no final_decision.json).

Authentication: if env var CLEANUP_SECRET is set, callers must supply it via
the X-Cleanup-Secret header. The lifespan auto-call in main.py bypasses HTTP
headers and is not affected by this check.
"""

import logging
import os
import shutil
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, Header, HTTPException

from backend.app.core.storage import get_storage_dir

logger = logging.getLogger(__name__)
router = APIRouter()


def get_session_retention_hours() -> int:
    """Return configured retention hours from SESSION_RETENTION_HOURS (default 48, min 1)."""
    raw = os.getenv("SESSION_RETENTION_HOURS", "48").strip()
    try:
        hours = int(raw)
    except ValueError:
        return 48
    return max(1, hours)


MAX_SESSION_AGE_HOURS = get_session_retention_hours()

# BUG 6 fix: secret key auth for the HTTP endpoint
CLEANUP_SECRET = os.getenv("CLEANUP_SECRET", "")


def _is_within_storage_root(candidate: Path, storage_root: Path) -> bool:
    """Ensure candidate resolves strictly inside storage_root (never root itself or outside)."""
    try:
        resolved_root = storage_root.resolve()
        resolved_target = candidate.resolve()
        return resolved_target != resolved_root and resolved_target.is_relative_to(resolved_root)
    except (OSError, ValueError):
        return False


async def _cleanup_internal(max_age_hours: int | None = None):
    """Delete old completed or abandoned session directories safely within storage root."""
    retention_hours = (
        get_session_retention_hours() if max_age_hours is None else max(1, int(max_age_hours))
    )
    storage = get_storage_dir()
    if not storage.exists():
        return {"deleted": 0, "skipped": 0, "cutoff": None, "retention_hours": retention_hours}

    cutoff = datetime.utcnow() - timedelta(hours=retention_hours)
    deleted = 0
    skipped = 0

    for session_dir in storage.iterdir():
        if not session_dir.is_dir():
            continue
        # Never follow symlinks/junctions or delete outside storage root
        if session_dir.is_symlink() or not _is_within_storage_root(session_dir, storage):
            skipped += 1
            logger.warning("Cleanup skipped directory outside storage root: %s", session_dir.name)
            continue

        state_file = session_dir / "interview_state.json"
        if state_file.exists():
            try:
                state_mtime = datetime.fromtimestamp(state_file.stat().st_mtime)
                if state_mtime < cutoff:
                    if (session_dir / "final_decision.json").exists():
                        shutil.rmtree(session_dir)
                        deleted += 1
                    else:
                        skipped += 1
            except Exception:
                skipped += 1
        else:
            try:
                dir_mtime = datetime.fromtimestamp(session_dir.stat().st_mtime)
                if dir_mtime < cutoff:
                    shutil.rmtree(session_dir)
                    deleted += 1
            except Exception:
                skipped += 1

    logger.info(
        "Session cleanup complete (retention_hours=%s): deleted=%s skipped=%s",
        retention_hours,
        deleted,
        skipped,
    )
    return {
        "deleted": deleted,
        "skipped": skipped,
        "cutoff": cutoff.isoformat(),
        "retention_hours": retention_hours,
    }


@router.post("/admin/cleanup")
async def cleanup_old_sessions(
    max_age_hours: int | None = None,
    x_cleanup_secret: str = Header(default=""),
    internal: bool = False,
):
    """Delete old completed or abandoned sessions.

    Requires X-Cleanup-Secret header when called over HTTP.
    """
    if not internal:
        if not CLEANUP_SECRET:
            raise HTTPException(503, "Cleanup endpoint disabled until CLEANUP_SECRET is set.")
        if x_cleanup_secret != CLEANUP_SECRET:
            raise HTTPException(403, "Invalid cleanup secret.")
    return await _cleanup_internal(max_age_hours)

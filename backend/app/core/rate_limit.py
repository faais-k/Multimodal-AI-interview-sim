"""
Simple in-memory per-session / per-IP, per-endpoint rate limiter.

IMPORTANT: Limits are stored in process memory and are NOT shared across
multiple uvicorn/gunicorn workers or container replicas. Use Redis or an
API gateway rate limiter for multi-process or multi-instance deployments.
"""

import asyncio
import os
from collections import defaultdict
from datetime import datetime, timedelta

_request_counts: dict = defaultdict(list)
_rate_lock: asyncio.Lock | None = None


def get_rate_limit_int(env_name: str, default: int, minimum: int = 1) -> int:
    """Read a positive integer rate-limit setting from env with safe fallback."""
    raw = os.getenv(env_name, "").strip()
    if not raw:
        return default
    try:
        return max(minimum, int(raw))
    except ValueError:
        return default


def _get_rate_lock() -> asyncio.Lock:
    global _rate_lock
    if _rate_lock is None:
        _rate_lock = asyncio.Lock()
    return _rate_lock


async def check_rate_limit(
    session_id: str,
    endpoint: str,
    max_requests: int = 30,
    window_seconds: int = 60,
) -> bool:
    """Return True if the request is allowed, False if rate limit exceeded.

    Tracks per (session_id, endpoint) pairs using a sliding time window.
    Expired timestamps are pruned on each check.
    """
    async with _get_rate_lock():
        key = f"{session_id}:{endpoint}"
        now = datetime.utcnow()
        window_start = now - timedelta(seconds=window_seconds)

        # Prune timestamps outside the current window
        _request_counts[key] = [ts for ts in _request_counts[key] if ts > window_start]

        if len(_request_counts[key]) >= max_requests:
            return False  # rate limit exceeded

        _request_counts[key].append(now)

        # Memory guard: prevent unbounded growth over many sessions
        if len(_request_counts) > 10000:
            empty_keys = [k for k, v in _request_counts.items() if not v]
            for k in empty_keys:
                del _request_counts[k]

        return True

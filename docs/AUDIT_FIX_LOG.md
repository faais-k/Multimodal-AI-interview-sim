# Audit Fix Log

Track every audited defect fix on branch `fix/audit-hardening`, one commit per issue.

| Issue | Files | Tests Added | Before / After Evidence | Status |
|---|---|---|---|---|
| IS-01 | `backend/app/main.py`, `backend/tests/test_smoke.py`, `docs/AUDIT_FIX_LOG.md` | Updated `test_cors_origins_resolution`; added `test_cors_blocks_untrusted_origin` and `test_cors_allows_configured_local_origin` | Before: default CORS origins included `"*"` and broad `vercel.app` regex (`test_smoke.py:38` asserted `"*" in origins`, encoding the defect). After: defaults to `["http://localhost:5173", "http://127.0.0.1:5173"]` with `regex=None`; `CORS_ORIGINS` (preferred) and `ALLOWED_ORIGINS` (legacy) override supported; untrusted `Origin` receives no ACAO header. `pytest`: `33/33` passed (`27%` baseline line cov). | Fixed |

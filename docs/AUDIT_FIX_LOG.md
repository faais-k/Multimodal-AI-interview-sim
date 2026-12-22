# Audit Fix Log

Track every audited defect fix on branch `fix/audit-hardening`, one commit per issue.

| Issue | Files | Tests Added | Before / After Evidence | Status |
|---|---|---|---|---|
| IS-01 | `backend/app/main.py`, `backend/tests/test_smoke.py`, `docs/AUDIT_FIX_LOG.md` | Updated `test_cors_origins_resolution`; added `test_cors_blocks_untrusted_origin` and `test_cors_allows_configured_local_origin` | Before: default CORS origins included `"*"` and broad `vercel.app` regex (`test_smoke.py:38` asserted `"*" in origins`, encoding the defect). After: defaults to `["http://localhost:5173", "http://127.0.0.1:5173"]` with `regex=None`; `CORS_ORIGINS` (preferred) and `ALLOWED_ORIGINS` (legacy) override supported; untrusted `Origin` receives no ACAO header. `pytest`: `33/33` passed (`27%` baseline line cov). | Fixed |
| IS-02 | `backend/app/api/routes/upload.py`, `backend/tests/test_upload.py` | 10 upload validation tests (`backend/tests/test_upload.py`) | Before: accepted zero-byte/corrupt PDFs & DOCX, did not check MIME/extension match or Windows backslash traversal, leaked server `saved_path`, and raised `WinError 32` (500) unlinking open temp file on oversize upload. After: enforces non-empty, `%PDF-`/ZIP/OLE2 magic bytes, MIME-vs-suffix check, POSIX+Windows filename sanitization + `relative_to`, closes handle before unlink (413), removes `saved_path` from JSON response. `pytest`: `43/43` passed. | Fixed |

# Deployment Notes — PR #1 (`fix/audit-hardening`, December 2026)

This document summarizes what runs on merge to `main`, Python/dependency compatibility, every user-visible behavior change, required deployment environment variables, smoke-test results, and the `IS-13` event-loop review.

> **Do not merge until `CORS_ORIGINS` is configured on the Hugging Face Space (or `VITE_API_BASE=/api` is set on Vercel).** See Section 1.

---

## 1. What Runs When PR #1 Is Merged to `main`

1. **Hugging Face Space sync (`.github/workflows/sync_to_hf.yml`):**
   - Triggers on `push` to `main` (and `workflow_dispatch`).
   - Uses secret **`HF_TOKEN`** only (`secrets.HF_TOKEN`).
   - Creates orphan branch `hf-space-deploy`, removes `frontend`, `.github`, `.planning`, `.agents`, `.superpowers`, and force-pushes to `https://huggingface.co/spaces/faais-k/ascent-interview-backend` (`main`).
   - Space visibility is documented as **Public** in `docs/DEPLOY_VERCEL_HF_SPACE.md` (not enforced by the workflow YAML).
   - **Yes, merging rebuilds and redeploys** the Docker container with the updated dependencies (`fastapi==0.168.4`, `starlette==1.11.2`, `transformers==4.55.4`, `sentence-transformers==5.7.0`, `pdfplumber==0.11.11`, `python-multipart==0.0.37`).
   - **`Dockerfile` gap (recommended follow-up):** `Dockerfile` runs `pip install -r requirements.txt` on `python:3.11-slim` **without** copying or passing `-c constraints.txt`. Bounds inside `requirements.txt` (`huggingface-hub>=0.26.0,<1.0`, `tokenizers>=0.21,<0.22`) reduce drift today, but passing `-c constraints.txt` is safer.
2. **Vercel frontend deploy (`frontend/`):**
   - Auto-deploys `frontend/` on merge to `main`.
   - `frontend/vercel.json` defines a same-origin rewrite `/api/:path*` → `https://faais-k-ascent-interview-backend.hf.space/api/:path*`.
   - **Breaking interaction:** `frontend/src/api/client.js:22-23` falls back to **direct cross-origin** `https://faais-k-ascent-interview-backend.hf.space/api` when `VITE_API_BASE` is unset on `*.vercel.app` (and `DEPLOY_VERCEL_HF_SPACE.md` recommends a direct cross-origin `VITE_API_BASE`). Because `IS-01` removed `*.vercel.app` regex matching from default CORS, **direct cross-origin Vercel calls will fail CORS** unless either:
     - `CORS_ORIGINS=https://ascent-intrv.vercel.app` (exact production origin) is set on the HF Space, **or**
     - `VITE_API_BASE=/api` is set on Vercel to use the existing `vercel.json` rewrite proxy.
3. **GitHub Actions CI:** Runs backend tests with coverage, frontend build, `pip-audit` (report-only), and secret scan.

---

## 2. Python Compatibility & Bug Caught in Pre-Merge Smoke Test

- **Requires Python `>= 3.11`** (matches `Dockerfile` `python:3.11-slim` and CI Python `3.12`).
- Fresh venv smoke test on **Python `3.10.11`** (`backups/venvs/is-py310-smoke`) **failed** `pip install -r requirements.txt -c constraints.txt` because `fastapi==0.168.4`, `python-multipart==0.0.37`, `black==26.12.0`, and `starlette 1.x` all require `Python >= 3.11`.
- **Startup crash caught and fixed:** FastAPI `0.168.4` stores included routers as `_IncludedRouter` objects without a `.path` attribute in `app.routes`. Prior `backend/app/main.py:97` raised `AttributeError: '_IncludedRouter' object has no attribute 'path'` during `uvicorn` startup (`lifespan`). Fixed in `backend/app/main.py` via `_iter_routes` with regression test `test_lifespan_startup_handles_included_routers` in `backend/tests/test_smoke.py`.

---

## 3. Live Smoke Test Results (Python `3.12`, No API Keys, Default CORS)

Run locally against `uvicorn backend.app.main:app --host 127.0.0.1 --port 8019 --workers 1` with `GROQ_API_KEY`, `HF_TOKEN`, `MONGODB_URL`, `FIREBASE_SERVICE_ACCOUNT`, `CORS_ORIGINS`, and `ALLOWED_ORIGINS` all empty:

| Check | Result |
|---|---|
| `GET /api/health` (`Origin: http://localhost:5173`) | `200`, `ACAO: http://localhost:5173`, `mode: "cpu"`, `embedding_model: "all-MiniLM-L6-v2"`, `asr_model: "faster-whisper-tiny"`, `llm_mode: "disabled"` |
| `GET /api/health` (`Origin: https://evil.example`) | `200`, **no** `Access-Control-Allow-Origin` header |
| `POST /api/session/create` (`Origin: http://localhost:5173`) | `200`, `ACAO: http://localhost:5173`, returned `session_id` |
| `POST /api/upload/resume` (valid `%PDF-1.4` stub) | `200`, `{'filename': 'cv.pdf', 'session_id': '...'}`, `saved_path` omitted, `ACAO: http://localhost:5173` |
| `POST /api/upload/resume` (zero-byte PDF) | `400`, `{'detail': 'Uploaded resume file is empty.'}`, `ACAO: http://localhost:5173` |
| `OPTIONS /api/upload/resume` preflight (`Origin: http://localhost:5173`) | `200`, `ACAO: http://localhost:5173` |
| Startup route log count | `33` routes logged cleanly (no `_IncludedRouter` crash) |
| Full backend suite (`pytest backend/tests`) | **`80 passed, 31 warnings in 11.88s`** (exit `0`) |
| Frontend production build (`frontend/`, `npm.cmd run build`) | Built cleanly in `12.75s` (exit `0`). CORS compatibility was verified via `Origin: http://localhost:5173` HTTP + `OPTIONS` preflight requests against the live server; no browser session was opened. |

---

## 4. User-Visible Behavior Changes

1. **CORS defaults (`backend/app/main.py`):** Only `http://localhost:5173` and `http://127.0.0.1:5173` are allowed by default (no `*`, no `*.vercel.app` regex, `allow_credentials=False`).
2. **Resume upload validation (`backend/app/api/routes/upload.py`):**
   - Rejects empty files (`400`), corrupt/invalid magic bytes (`%PDF-`, DOCX ZIP `PK\x03\x04`, DOC OLE2 → `400`), mismatched content-type or unsupported extensions (`415`), and files over `10 MB` (`413`).
   - Sanitizes filenames (POSIX/Windows traversal stripped) and **no longer returns `saved_path`** in JSON responses (`{ "filename", "session_id" }` only).
3. **Startup session cleanup (`backend/app/api/routes/cleanup.py`):** Retention controlled by `SESSION_RETENTION_HOURS` (default `48`, minimum `1`). Refuses to follow symlinks or delete outside `STORAGE_DIR`.
4. **Rate limits (`backend/app/core/rate_limit.py`):** Configurable via env vars; still **in-memory and per-process** (not shared across multiple workers or replicas).
5. **Offline prompt-injection heuristic (`backend/app/core/prompt_safety.py`, `score_text.py`):** Runs deterministically before embedding lookup inside `_check_cheating_sync` and always returns a structured dict (`is_injection`, `reason`, `matched_patterns`). This is a **heuristic only**, not a guarantee against prompt injection.
6. **Firebase Auth (`backend/app/core/auth.py`):** `get_current_user` fails closed with HTTP **`503`** when Firebase Admin credentials are not configured (instead of skipping/failing unpredictably); invalid/missing tokens return `401`.
7. **Pinned GPU Hugging Face revisions (`backend/app/core/ml_models.py`):** GPU causal LM loading requires `HF_LLM_REVISION` unless `HF_ALLOW_UNPINNED_MODELS=true`.

---

## 5. Environment Variables Reference

| Variable | Default / Required | Purpose |
|---|---|---|
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | **Required in prod** for cross-origin Vercel calls (e.g. `https://ascent-intrv.vercel.app`). Legacy `ALLOWED_ORIGINS` also supported. |
| `APP_STAGE` | `development` (`production` in Docker) | Environment stage reported by `/api/health`. |
| `STORAGE_DIR` | `storage` (`/tmp/ascent-storage` in Docker) | Session files and model cache root. |
| `SESSION_RETENTION_HOURS` | `48` (min `1`) | Hours before completed/abandoned sessions are deleted on startup/cleanup. |
| `SESSION_CREATE_RATE_LIMIT` / `SESSION_CREATE_RATE_WINDOW_SECONDS` | `10` / `3600` | In-memory per-process session creation limit. |
| `SCORE_TEXT_RATE_LIMIT` / `SCORE_TEXT_RATE_WINDOW_SECONDS` | `60` / `60` | In-memory per-process scoring limit. |
| `MAX_ANSWER_LENGTH` / `MIN_ANSWER_LENGTH` | `10000` / `10` | Answer length bounds (characters). |
| `ADMIN_SECRET` / `CLEANUP_SECRET` / `METRICS_TOKEN` | unset | Auth headers for admin, cleanup, and metrics endpoints (**set in prod**). |
| `HF_TOKEN` / `GROQ_API_KEY` / `GROQ_MODEL` | unset / `qwen/qwen3.8-27b` | Optional LLM API providers (CPU mode falls back to cosine similarity without keys). |
| `HF_API_MODEL` / `LLM_EAGER_LOAD` | `Qwen/Qwen2.5-7B-Instruct` / `false` | Optional Hugging Face model configuration. |
| `HF_LLM_REVISION` / `HF_ALLOW_UNPINNED_MODELS` | unset / `false` | **Required on GPU** to pin model downloads to a commit SHA. |
| `LLM_TIMEOUT_SECONDS` / `LLM_MAX_RETRIES` / `LLM_RETRY_BASE_DELAY` | `30` / `2` / `1.5` | AI gateway timeout and retry tuning. |
| `MONGODB_URL` / `MONGODB_DB` | unset / `ai_interview_sim` | Optional MongoDB persistence (flat-file fallback if unset). |
| `FIREBASE_SERVICE_ACCOUNT` / `FIREBASE_CREDENTIALS` | unset / `backend/secrets/firebase-admin.json` | Optional Firebase Admin credentials (auth endpoints return `503` if unset). |
| `LOG_LEVEL` | `INFO` | Python logging level. |
| `VITE_API_BASE` (frontend) | `http://127.0.0.1:8000/api` (or HF direct on `*.vercel.app`) | Set to `/api` on Vercel to use the same-origin proxy rewrite in `vercel.json`. |

---

## 6. `IS-13` Event-Loop Blocking Review (Report Only — No Refactor)

- **Already offloaded via `asyncio.to_thread`:**
  - `score_text.py` (embeddings, anti-cheat, `detect_topic`, relevance, LLM eval)
  - `answer_audio.py:131` (`transcribe_audio`)
  - `interview_plan.py:736` (`_pregenerate_followups`)
  - `ai_gateway.py:140` (provider calls)
- **Remaining blocking sites found:**
  1. `backend/app/api/routes/analytics_report.py:356` — `async def generate_analytics` calls `_llm_generate_suggestions(...)` synchronously on the event loop (which invokes `llm_generate`).
  2. `backend/app/main.py:85` — `async def lifespan` calls `load_models()` synchronously during startup (blocks startup readiness loop only, not runtime requests).
- **Proposed minimal fix (not applied in this PR):** Wrap `_llm_generate_suggestions(...)` at `analytics_report.py:356` in `await asyncio.to_thread(...)`, optionally wrap `load_models()` in `await asyncio.to_thread(load_models)`, and move `rate_limit.py` state to Redis before scaling beyond `--workers 1`.

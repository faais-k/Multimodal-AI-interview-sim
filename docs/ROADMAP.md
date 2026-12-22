# Roadmap — Items Not Automatable Offline

These items were intentionally **not** faked or mocked as real-world proof during the December 2026 audit-hardening pass.

## Pending Real-World Evaluations

1. **Human-labeled scoring agreement**
   - Need human-graded interview answers (target `n >= 50`) to measure correlation, MAE, and Cohen's kappa against cosine and LLM scores.
2. **Real-speech WER**
   - Need real recorded interview audio clips (clean, noisy, and accented subsets) with human reference transcripts. Earlier WER checks used synthetic TTS clips only (T5).
3. **Live LLM / Groq evaluation**
   - All tests in CI run offline with `$0` API calls and template/cosine fallbacks. Evaluate live Groq/HF/Qwen scoring quality, latency, and prompt-injection resistance separately with explicit API budget.
4. **Live Firebase & MongoDB integration tests**
   - Current tests mock `firebase_admin.auth.verify_id_token` (`backend/tests/test_auth.py`) and MongoDB (`backend/tests/test_session_state_machine.py`). Verify against real staging services before external launch.
5. **Real-world resume PDF layout benchmark**
   - The `42/42` multi-layout test (`backend/tests/test_parse_resume_layouts.py`) is **synthetic** (T5 plain-text templates). Benchmark on consenting, anonymized real PDFs and DOCX files.

## Engineering Follow-Ups

- **IS-13 (optional concurrency ladder):** `score_text.py` already offloads blocking ML calls (`_check_cheating_sync`, `_compute_score_sync`, `detect_topic`, `_check_relevance`, `_llm_evaluate_answer`) via `asyncio.to_thread`, so the FastAPI event loop is not blocked. Single-worker CPU throughput under `c = 1, 2, 4, 8` remains CPU-bound; horizontal scaling requires externalizing rate limiting (`rate_limit.py` is per-process in-memory) to Redis.
- **Remaining dependency advisories (`IS-07`):** `transformers==4.55.4` (`11` unique advisories; newer fixes require `transformers 5.x` which conflicts with `tokenizers<0.22` / `faster-whisper==1.0.3`), `accelerate==1.6.0` (`1`, no fix version reported), and `pillow==13.0.0` (`1`, no fix version reported). Re-evaluate upgrading `faster-whisper` + `transformers 5.x` together.
- **Historical git secret (`60fbe12`):** `colab_server.ipynb:579` (deleted from `HEAD` in `c0cc385`) contained an ngrok authtoken. Token was rotated by the owner on `2026-12-22`; `.gitleaksignore` suppresses only that single rotated fingerprint so CI scans all new commits strictly.

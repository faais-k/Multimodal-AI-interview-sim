# Security Notes — Remaining Dependency Advisories (December 2026)

Generated from `pip-audit -r requirements.txt` (local run on `fix/audit-hardening`, `is-pip-audit-after-req.json`) and CI run `51002369096` (`16` raw rows = **`13` unique advisories** across `3` packages; `PYSEC-2026-2288`, `PYSEC-2026-2289`, and `PYSEC-2026-2290` appear twice in CI's raw table).

> **Important:** This is **not** a "no vulnerabilities" statement. Do not ignore these advisories when upgrading `faster-whisper` or deploying GPU checkpoints from untrusted sources.

## Reachability & Fix Availability Summary

| Package | Version | Advisory ID (Aliases) | Fix Available? | Reachable in `backend/app`? | Basis / Mitigation |
|---|---|---|---|---|---|
| `transformers` | `4.55.4` | `PYSEC-2025-214` (`CVE-2025-14926`) | None listed in OSV | **No** | SEW `convert_config` not used. |
| `transformers` | `4.55.4` | `PYSEC-2025-215` (`CVE-2025-14927`) | None listed in OSV | **No** | SEW-D `convert_config` not used. |
| `transformers` | `4.55.4` | `PYSEC-2025-216` (`CVE-2025-14928`) | None listed in OSV | **No** | HuBERT `convert_config` not used. |
| `transformers` | `4.55.4` | `PYSEC-2025-217` (`CVE-2025-14929`) | None listed in OSV | **No** | X-CLIP checkpoint conversion not used. |
| `transformers` | `4.55.4` | `PYSEC-2025-218` (`CVE-2025-14930`) | None listed in OSV | **No** | GLM4 deserialization not used. |
| `transformers` | `4.55.4` | `PYSEC-2026-2288` (`CVE-2026-1839`, `GHSA-69w3-r845-3855`) | `5.0.0rc3` / `5.0.0` | **No** | `Trainer._load_rng_state()` never imported/called. |
| `transformers` | `4.55.4` | `PYSEC-2026-2289` (`CVE-2026-4372`, `GHSA-29pf-2h5f-8g72`) | `5.3.0` | **Conditional (GPU only)** | `AutoModelForCausalLM.from_pretrained` is only executed when `CUDA` is available (`ml_models.py:323`). Mitigated by `trust_remote_code=False` and mandatory `HF_LLM_REVISION` SHA pin (`IS-06`). Not executed on CPU Spaces. |
| `transformers` | `4.55.4` | `PYSEC-2026-2290` (`CVE-2026-5241`, `GHSA-fgcw-684q-jj6r`) | `5.5.0` (CI table) | **No** | LightGlue model loading not used. |
| `transformers` | `4.55.4` | `PYSEC-2026-3929` (`CVE-2026-9856`, `GHSA-xrqw-3rrv-vx5w`) | `5.10.0` | **No** | `save_pretrained()` never called. |
| `transformers` | `4.55.4` | `PYSEC-2026-4174` (`CVE-2026-80047`, `GHSA-x9r9-c232-4q39`) | `> 5.8.1` (none listed in OSV for 4.x) | **Low / Mitigated (GPU only)** | `trust_remote_code=False` + mandatory `HF_LLM_REVISION` SHA pin on GPU; never executed on CPU. Review upstream fix before deploying GPU models. |
| `transformers` | `4.55.4` | `CVE-2026-145808` (`GHSA-p9cj-vqc4-6qf6`) | `5.25.0` | **No** | `transformers serve` CLI (`/load_model`, `/v1/audio/transcriptions`) is never invoked. |
| `accelerate` | `1.6.0` | `PYSEC-2026-3804` (`CVE-2026-69112`, `GHSA-4j2p-28q2-5m79`) | None listed (affected through `1.14.0`) | **Indirect / GPU only** | Never imported directly in `backend/app`. Used transitively only when `device_map="auto"` runs on GPU with `HF_LLM_REVISION`-pinned weights. |
| `pillow` | `13.0.0` | `CVE-2026-137940` (`GHSA-rr9w-vmjp-9cg9`) | None listed in OSV | **No** | `PIL`/`Pillow` and `ImageMath` are never imported in `backend/app` (transitive dependency of `pdfplumber`). |

## Why `transformers` Remains on `4.55.4`

- `faster-whisper==1.0.3` and `transformers 4.x` require `huggingface-hub<1.0` and `tokenizers<0.22` (`constraints.txt`).
- Clearing the `transformers` advisories with `5.x` fixes requires upgrading `faster-whisper` and re-testing ASR + `sentence-transformers` + `AutoModelForCausalLM` together.
- Earlier baseline (`requirements.txt` before `IS-07`) had **`45` unique advisories across `11` packages**; `IS-07` removed all `32` advisories across `starlette`, `python-multipart`, `black`, `requests`, `pdfminer-six`, `sentence-transformers`, `python-dotenv`, and `pytest`.

## Historical Secret Note

- `colab_server.ipynb:579` in historical commit `60fbe123b4176fdf13aaf9cfb8678df4b0e880c4` (file removed from `HEAD` in `c0cc385`) contained an ngrok authtoken.
- Owner confirmed rotation/revocation on `2026-12-22`. History was not rewritten. `.gitleaksignore` suppresses only that single rotated fingerprint so CI scans every other commit and all new changes strictly.

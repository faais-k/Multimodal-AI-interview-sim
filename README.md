---
title: Multimodal AI Interview Simulator
emoji: 🤖
colorFrom: blue
colorTo: green
sdk: docker
app_port: 7860
pinned: true
---

<div align="center">

# ✨ Multimodal AI Interview Simulator

### AI-powered interviews with speech, video, resume intelligence, async scoring, and production-ready fallback orchestration.

[![Backend](https://img.shields.io/badge/Backend-FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Frontend](https://img.shields.io/badge/Frontend-React%20%2B%20Vite-61DAFB?style=for-the-badge&logo=react&logoColor=111111)](https://react.dev)
[![License](https://img.shields.io/badge/License-MIT-22C55E?style=for-the-badge)](LICENSE)

</div>

---

## 💫 About This Project

**Multimodal AI Interview Simulator** is a production-oriented interview platform that turns a resume into a guided interview, captures spoken or typed answers, evaluates responses through a hybrid AI scoring pipeline, and returns structured feedback with analytics.

It is built like a real deployment target, not just a notebook demo:

- 🔭 Resume-aware interview generation with personalized question plans
- 🎙️ Audio answer transcription through `faster-whisper` (question playback uses browser Web Speech API `speechSynthesis` in `Interview.jsx`; there is **no** backend TTS service)
- 🧠 Hybrid scoring with semantic similarity plus optional LLM evaluation
- 🔁 Multi-provider AI gateway with retry, timeout, and fallback routing
- 🧍 Camera/posture and anti-cheat signals from the browser
- 📊 Analytics, reports, Prometheus metrics, and request tracing
- 🧱 MongoDB-backed interview state machine with refresh-safe recovery and flat-file fallback
- 🚀 Docker backend for Hugging Face Spaces and Vercel frontend deployment

---

## 🚀 Featured Build

| Layer | What it does |
|---|---|
| **Client / Frontend** | React 19, Vite, TailwindCSS, Firebase Auth, camera/mic capture, real-time interview UI |
| **API Layer** | FastAPI routes for sessions, uploads, scoring, posture, reports, health, metrics, and admin flows |
| **Core Services** | Interview orchestration, ASR, AI gateway, scoring coordinator, feedback generation, analytics |
| **Data Layer** | MongoDB for users, interviews, responses, session state, analytics, and logs |
| **AI Fallback Chain** | Hugging Face Inference API → local GPU inference → template evaluator |
| **Deployment** | Backend on Hugging Face Docker Space, frontend on Vercel |

🔗 **Live Demo:** [https://ascent-intrv.vercel.app](https://ascent-intrv.vercel.app)

---

## 🏗️ System Architecture

<p align="center">
  <img src="./frontend/public/Arch.png" alt="Multimodal AI Interview Simulator system architecture" width="100%">
</p>

---

## ✨ Key Engineering Features

| Feature | Implementation |
|---|---|
| 📄 **Resume Intelligence** | Parses PDF/DOCX resumes and extracts skills, projects, experience, and role context |
| 🧩 **Interview State Machine** | MongoDB-backed session state with idempotent next-question recovery |
| 🎤 **Speech Pipeline** | `faster-whisper` transcription with CPU-friendly deployment support |
| 🧠 **Split-Lock Scoring** | Fast cosine similarity path plus async LLM evaluation path |
| 🔁 **AI Gateway** | Provider routing, timeout handling, retries, exponential backoff, and template fallback |
| 🛡️ **Anti-Cheat Signals** | Fullscreen checks, tab-switch detection, face/posture events, and violation logging |
| 📈 **Observability** | Request IDs, `/api/health`, `/api/metrics`, Prometheus client, latency/error metrics |
| 🐳 **Cloud-Ready Runtime** | Single-worker Docker backend tuned for Hugging Face Spaces memory limits |

---

## 🧠 AI + Scoring Pipeline

```mermaid
flowchart LR
    A[Answer submitted] --> B[Transcribe audio or accept text]
    B --> C[Cosine similarity fast score]
    B --> D[LLM evaluation async score]
    C --> E[Weighted merge]
    D --> E
    E --> F[Final score + feedback]
    F --> G[Persist report and analytics]
```

The scoring system is designed to stay useful even when external AI calls fail. The platform tries the best provider first, falls back cleanly, and still returns feedback instead of leaving the candidate stuck.

---

## 🌐 Socials

[![LinkedIn](https://img.shields.io/badge/LinkedIn-0077B5?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/faais-k/)
[![Email](https://img.shields.io/badge/Email-D14836?style=for-the-badge&logo=gmail&logoColor=white)](mailto:faaisbinkasim@gmail.com)

---

## 💻 Tech Stack

![Python](https://img.shields.io/badge/Python-3670A0?style=for-the-badge&logo=python&logoColor=ffdd54)
![FastAPI](https://img.shields.io/badge/FastAPI-005571?style=for-the-badge&logo=fastapi)
![React](https://img.shields.io/badge/React-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)
![Vite](https://img.shields.io/badge/Vite-646CFF?style=for-the-badge&logo=vite&logoColor=white)
![TailwindCSS](https://img.shields.io/badge/TailwindCSS-38B2AC?style=for-the-badge&logo=tailwind-css&logoColor=white)
![Firebase](https://img.shields.io/badge/Firebase-039BE5?style=for-the-badge&logo=firebase)
![MongoDB](https://img.shields.io/badge/MongoDB-4EA94B?style=for-the-badge&logo=mongodb&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?style=for-the-badge&logo=pytorch&logoColor=white)
![Hugging Face](https://img.shields.io/badge/Hugging%20Face-FFD21E?style=for-the-badge&logo=huggingface&logoColor=111111)
![Docker](https://img.shields.io/badge/Docker-0DB7ED?style=for-the-badge&logo=docker&logoColor=white)
![Vercel](https://img.shields.io/badge/Vercel-000000?style=for-the-badge&logo=vercel&logoColor=white)
![Prometheus](https://img.shields.io/badge/Prometheus-E6522C?style=for-the-badge&logo=prometheus&logoColor=white)
![FFmpeg](https://img.shields.io/badge/FFmpeg-171717?style=for-the-badge&logo=ffmpeg&logoColor=5cb85c)
![OpenAPI](https://img.shields.io/badge/OpenAPI-000000?style=for-the-badge&logo=openapiinitiative&logoColor=white)

---

## 📊 Evaluation and Known Limitations (December 2026)

All figures below come from offline automated runs on branch `fix/audit-hardening` (see [`docs/AUDIT_FIX_LOG.md`](docs/AUDIT_FIX_LOG.md) and [`docs/ROADMAP.md`](docs/ROADMAP.md)). No production readiness, live-integration proof, or zero-vulnerability claims are made.

| Check | Result | Notes / Scope |
|---|---|---|
| **Backend unit/integration tests** | **`79/79` passed** | Offline (`GROQ_API_KEY`, `HF_TOKEN`, `MONGODB_URL` unset) |
| **Backend line coverage** | **`52%`** (`3,948` stmts) | Up from `27%` baseline (`33` tests) |
| **Resume parser multi-layout (synthetic, T5)** | **`42/42` across 7 layouts** | Synthetic plain-text templates (`test_parse_resume_layouts.py`), **not** real-world PDF accuracy (was `12/42` name, `10/42` projects) |
| **Prompt-injection detector (synthetic, T5)** | **`31/32` caught, `0/32` FP** (`FPR=0.0%`) | Deterministic offline **heuristic only** (`prompt_safety.py`), **not** a security guarantee against adaptive attacks |
| **Complexity hotspots (`radon cc`)** | `aggregate_scores` `110→22`, `generate_analytics` `67→<11`, `decide_next_question` `44→15` | Locked with end-to-end characterization tests |
| **`pip-audit -r requirements.txt`** | **`45 → 13` unique advisories** | Remaining: `transformers==4.55.4` (`11`), `accelerate==1.6.0` (`1`), `pillow==13.0.0` (`1`) — see [`docs/ROADMAP.md`](docs/ROADMAP.md) |
| **Human-labeled scoring / real-speech WER / live LLM** | **Not yet measured** | See [`docs/ROADMAP.md`](docs/ROADMAP.md) |

**Additional operational caveats:**
- **Rate limiting** (`rate_limit.py`) is in-memory and **per process** (not shared across multiple workers or replicas).
- **CORS** defaults strictly to `http://localhost:5173` and `http://127.0.0.1:5173` (no wildcard `*`). Set `CORS_ORIGINS` (or legacy `ALLOWED_ORIGINS`) in production.
- **TTS:** Question audio playback relies on the browser Web Speech API; backend TTS is **not implemented**.
- **Async ML offload (`IS-13`):** `score_text.py` delegates blocking embedding/LLM calls via `asyncio.to_thread`; single-worker CPU throughput remains CPU-bound.

---

## ⚡ Quick Start

### 1. Backend

```bash
python -m venv venv
source venv/Scripts/activate
pip install -r requirements.txt -c constraints.txt
uvicorn backend.app.main:app --host 127.0.0.1 --port 7860 --workers 1
```

API docs will be available at:

```text
http://localhost:7860/docs
```

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend will usually run at:

```text
http://localhost:5173
```

---

## 🔐 Environment Variables

### Backend `.env`

```env
APP_STAGE=development
STORAGE_DIR=storage
MONGODB_URL=mongodb://localhost:27017
MONGODB_DB=ai_interview_sim
HF_TOKEN=hf_your_token_here
HF_API_MODEL=Qwen/Qwen2.5-72B-Instruct
HF_LLM_REVISION= # Required 40-char commit SHA for local GPU LLM downloads
CORS_ORIGINS=http://localhost:5173
SESSION_RETENTION_HOURS=48
SESSION_CREATE_RATE_LIMIT=10
SESSION_CREATE_RATE_WINDOW_SECONDS=3600
SCORE_TEXT_RATE_LIMIT=60
SCORE_TEXT_RATE_WINDOW_SECONDS=60
ADMIN_SECRET=set_a_strong_secret
CLEANUP_SECRET=set_a_strong_secret
FIREBASE_SERVICE_ACCOUNT='{"type":"service_account"}'
```

### Frontend `frontend/.env`

```env
VITE_API_BASE=http://127.0.0.1:7860/api
VITE_ENABLE_AUDIO_INPUT=true
VITE_FIREBASE_API_KEY=your_key
VITE_FIREBASE_AUTH_DOMAIN=your_project.firebaseapp.com
VITE_FIREBASE_PROJECT_ID=your_project_id
VITE_FIREBASE_APP_ID=your_app_id
```

---

## 🚢 Deployment Notes

| Target | Setup |
|---|---|
| **Hugging Face Spaces** | Uses the YAML block at the top of this README plus the root `Dockerfile` |
| **Vercel** | Deploy `frontend/` as a Vite app and set `VITE_API_BASE` to the HF Space backend URL |
| **MongoDB Atlas** | Add `MONGODB_URL` and `MONGODB_DB` for persistent interview/session analytics |
| **Firebase** | Configure frontend Firebase env values and backend service account for auth checks |

For the full deployment guide, see [`docs/DEPLOY_VERCEL_HF_SPACE.md`](docs/DEPLOY_VERCEL_HF_SPACE.md).

---


## 🛡️ License

MIT License. Built for interview practice, applied AI learning, and real-world deployment experiments.

# Cognitive Guard

Cognitive Guard sits between a user and a main LLM. It first judges the current task and learning state, then decides whether to answer directly or guide the user.

This repository is the Phase 1 skeleton for the NEXUS HK team project.

## What works now

- FastAPI backend with `/api/v1/health`, `/api/v1/gate/evaluate`, and `/api/v1/chat`
- Minimal Gate Agent that returns structured JSON
- Baseline policy, prompt injection, local state, and redacted logs
- Web demo: ask a question, see the reply, badge, and Gate JSON
- Smoke / demo JSONL cases and evaluation scripts

If no API key is configured, the app starts in **mock mode** so the demo can still run.

## Quick start

```powershell
cd D:\黑客松\cognitiveGuard
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
python scripts\check_env.py
python -m backend.main
```

Open http://127.0.0.1:8000

Each teammate should put **their own** OpenDev / NextRouter key in local `.env`. Do not commit `.env` and do not share keys.

```env
OPENDEV_API_KEY=sk-...
OPENDEV_BASE_URL=https://api.openai-next.com/v1
GATE_MODEL=gpt-4o-mini
MAIN_MODEL=gpt-4o-mini
MOCK_MODE=false
```

Copy model IDs from https://credits.next-router.org/guide/resources. `GATE_MODEL` is the cheap assessment model; `MAIN_MODEL` is the answering model. Restart `python -m backend.main` after editing `.env`.

## Repository layout

```text
backend/                 API, Gate Agent, policy, injector, state, logs
frontend/demo-web/       Phase 1 web prototype
frontend/extension/      optional plugin placeholder
schemas/                 Gate, chat, and benchmark JSON Schema
datasets/                smoke, demo, and later benchmark splits
eval/                    Gate evaluation scripts and rubric
docs/                    project description, architecture, API, demo script
training/                optional later small-model experiments
scripts/                 environment and schema checks
```

## Phase 1 acceptance

- Project starts
- API can answer through mock mode or a real model
- Web page can send a question and show the result
- Gate Agent returns structured JSON
- Project description draft exists
- First cases can be loaded and reviewed

## Notes

- Browser extension and small-model training are optional and do not block the MVP.
- Public datasets should be downloaded into `datasets/raw/` only after license checks.

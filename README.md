# Cognitive Guard

Cognitive Guard 要解决的是学习场景里的认知外包：通用大模型默认直接给出完整答案，学习者可能在没有主动选择的情况下跳过理解、推导和验证。我们不训练一个更会答题的模型，而是在用户和主模型之间加一层独立中间件。系统先判断当前是不是学习任务、用户有没有明确要求直接给答案，再决定直接协助，或用 L1 到 L3 的不同强度进行引导。技术上使用 FastAPI、结构化 Gate 评估、确定性策略规则、动态 Prompt 注入，以及 OpenAI 兼容的大模型 API。当前已经完成可运行的 Phase 1 原型：网页可以提问，Gate 能返回结构化判断，系统能显示干预等级和理由，并支持紧急放行。L0–L3 提示词、完整左右对比和正式评测还在继续完善。

更完整的说明见：

- [项目说明](docs/project_description.md)
- [L0–L3 判定规则](docs/decision_rules.md)
- [每周进度](docs/weekly_progress.md)

## What works now

- FastAPI backend with `/api/v1/health`, `/api/v1/gate/evaluate`, and `/api/v1/chat`
- Minimal Gate Agent that returns structured JSON
- Baseline policy, prompt injection, local state, and redacted logs
- Web demo: ask a question, upload images or text/PDF files, download returned files, generate a learning-summary PDF, see the reply, badge, and Gate JSON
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
MAIN_MODEL=gpt-5.4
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
docs/                    项目说明、判定规则、每周进度、架构和演示脚本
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

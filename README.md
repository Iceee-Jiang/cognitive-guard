# Cognitive Guard

Cognitive Guard 要解决的是学习场景里未经选择的认知代劳：通用大模型默认直接给出完整答案，学习者可能在没有主动选择的情况下跳过理解、推导和验证。我们不训练一个更会答题的模型，而是在用户和主模型之间加一层可解释、可评测、可由用户主动放行的学习保护网关。系统先判断当前是否处于学习情境、用户有没有明确放行，再决定直接协助，或用 L1 到 L3 的不同强度进行引导。Gate 输出结构化 JSON，网页分开显示干预等级、任务意图、学习情境、身份判断、掌握状态和判定理由。技术上使用 FastAPI、结构化 Gate 评估、确定性策略规则、动态 Prompt 注入，以及 OpenAI 兼容的大模型 API。当前已经完成可运行原型：网页可以提问、上传图片和文件、生成学习总结 PDF，Gate 能返回结构化判断，系统能显示干预等级和理由，并支持紧急放行和普通模型对照。另一组复核后的 201 条 v1.0 测试集已合入本机 `datasets/benchmark/v1.0/`，评测步骤见下方和 `docs/benchmark_v1.0.md`。

更完整的说明见：

- [项目说明](docs/project_description.md)
- [L0–L3 判定规则](docs/decision_rules.md)
- [每周进度](docs/weekly_progress.md)
- [实验与改动流水账](docs/experiment_log.md)
- [v1.0 本地评测说明](docs/benchmark_v1.0.md)
- [v1.0 第一次全量评测](docs/v1_eval_2026-12-27.md)

## What works now

- FastAPI backend with `/api/v1/health`, `/api/v1/gate/evaluate`, and `/api/v1/chat`
- Gate Agent that returns structured JSON for learning context, intent, mastery, identity, and intervention
- Policy engine and prompt injection for L0–L3, plus emergency override
- Web demo: ask a question, upload images or text/PDF files, download returned files, generate a learning-summary PDF, see the reply, badge, rationale, and Gate JSON
- Guard mode and raw-model comparison
- Smoke / demo JSONL cases and evaluation scripts
- Local v1.0 201-case benchmark runner, including `override_manual`

If no API key is configured, the app starts in **mock mode**. Mock mode checks the page, fields, and override flow; it does not measure real Gate quality. With a personal API key, Gate and the main model use live calls.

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
IMAGE_MODEL=gpt-image-2
MOCK_MODE=false
```

Copy model IDs from https://credits.next-router.org/guide/resources. `GATE_MODEL` is the cheap assessment model; `MAIN_MODEL` is the answering model. Restart `python -m backend.main` after editing `.env`.

## v1.0 benchmark

The reviewed 201-case set is stored locally in `datasets/benchmark/v1.0/`. It contains restricted third-party dialogues, so that folder stays off the public GitHub repo. Teammates who only have the GitHub download should copy `CognitiveGuard_v1.0_提交包` into that path first.

Schema check, no API calls:

```powershell
.\.venv\Scripts\Activate.ps1
python scripts\validate_schema.py
python eval\run_v1_benchmark.py --skip-live
```

Live Gate eval, using each person's own API key:

```powershell
python eval\run_v1_benchmark.py --split demo
python eval\run_v1_benchmark.py --split full
```

Start with the 6-case demo split. The full 201-case run costs Credits and takes longer. Details, including the override CSV and license warning, are in [v1.0 本地评测说明](docs/benchmark_v1.0.md).

## Repository layout

```text
backend/                 API, Gate Agent, policy, injector, state, logs
frontend/demo-web/       Phase 1 web prototype
frontend/extension/      optional plugin placeholder
schemas/                 Gate, chat, and benchmark JSON Schema
datasets/                smoke, demo, and local v1.0 benchmark files
eval/                    Gate evaluation scripts and rubric
docs/                    项目说明、判定规则、每周进度、v1.0 评测说明、架构和演示脚本
training/                optional later small-model experiments
scripts/                 environment and schema checks
```

## Phase 1 acceptance

- Project starts
- API can answer through mock mode or a real model
- Web page can send a question and show the result
- Gate Agent returns structured JSON
- Project description covers the problem, method, stack, and current status
- First cases can be loaded and reviewed
- Formal eval tables can now be produced from the local v1.0 benchmark

## Notes

- Browser extension and small-model training are optional and do not block the MVP.
- Public datasets should be downloaded into `datasets/raw/` only after license checks.

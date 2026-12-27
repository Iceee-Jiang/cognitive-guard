# Cognitive Guard 测试集 v1.0 本地评测说明

这份说明给本组同学用。v1.0 提交包已经按原目录合进本机项目的 `datasets/benchmark/v1.0/`。其中 Google Education Dialogue 50 条许可未解决，整包只用于本项目提交、评审和内部研发，**不要把这个文件夹推到公开 GitHub，也不要再分发原始对话**。

公开仓库会忽略 `datasets/benchmark/v1.0/`。如果别人从 GitHub 下载代码后看不到这 201 条，需要把本地的 `CognitiveGuard_v1.0_提交包` 整夹复制到：

```text
D:\黑客松\cognitiveGuard\datasets\benchmark\v1.0
```

复制后应能看到：

- `01_数据/cognitive_guard_benchmark_v1.0.jsonl`：201 条主数据
- `03_运行输入/runtime_inputs_v1.0.csv`：每条的 `override_manual`
- `07_Demo子集/demo_cases_v1.0.jsonl`：6 条演示子集

## 每个人先准备自己的环境

每位同学只用自己的 Credits API Key。不要把 `.env` 提交到 Git，也不要把 Key 发给别人或放到共享后端。

```powershell
cd D:\黑客松\cognitiveGuard
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

编辑 `.env`，填入自己的 Key：

```env
OPENDEV_API_KEY=sk-...
OPENDEV_BASE_URL=https://api.openai-next.com/v1
GATE_MODEL=gpt-4o-mini
MAIN_MODEL=gpt-5.4
IMAGE_MODEL=gpt-image-2
MOCK_MODE=false
```

然后检查环境：

```powershell
python scripts\check_env.py
```

## 先做不花钱的检查

这一步只核对 JSONL 是否符合 Schema，不调用模型：

```powershell
.\.venv\Scripts\Activate.ps1
python scripts\validate_schema.py
python eval\run_v1_benchmark.py --skip-live
```

通过时应看到 `All checked cases match benchmark_case_schema.json`。

离线回归也可以先跑：

```powershell
python -m unittest eval.test_gate_hints eval.test_gate_release eval.test_gate_hints_v2 eval.test_prompt_injector
```

## 再跑真实 Gate 评测

真实评测会调用 Gate 模型，消耗 Credits。建议先跑 6 条 Demo，确认流程通了，再决定是否跑完整 201 条。

6 条 Demo：

```powershell
.\.venv\Scripts\Activate.ps1
python eval\run_v1_benchmark.py --split demo
```

完整 201 条：

```powershell
python eval\run_v1_benchmark.py --split full
```

如果只想先试前几条：

```powershell
python eval\run_v1_benchmark.py --split demo --limit 2
```

评测脚本会：

1. 读取对应 JSONL 的 `history` 和 `current_message`
2. 从 `runtime_inputs_v1.0.csv` 读取该条 `override_manual`
3. 调用 Gate，再经 Policy Engine 得到最终等级
4. 把预测写到 `eval/results/`，并打印意图、情境、掌握状态、Gate 等级和最终干预等级准确率

`CG-SYN-025` 和 `CG-SYN-026` 的 `override_manual=true`，这两条应按紧急放行得到 L0。只在文字里要求“直接给答案”、但开关为 false 的条目，不会自动放行。

结果文件默认在：

- `eval/results/v1_demo_gate.jsonl`
- `eval/results/v1_demo_metrics.json`
- `eval/results/v1_full_gate.jsonl`
- `eval/results/v1_full_metrics.json`

这些结果默认不进 Git。

## 打开网页 Demo

```powershell
python -m backend.main
```

浏览器打开 http://127.0.0.1:8000 。网页演示和批量评测是分开的：网页用来看单轮判断和回答，批量评测用来对 201 条打分。

## 看结果时注意

- 正式主文件是 201 条，不是旧的 `temp_small.jsonl`。
- Demo 6 条只是全量子集，报告里要写明这一点。
- 建议分组 `06_建议分组/` 是 141/30/30，seed `20261227`，不是未接触过的独立保留集。
- 当前代码的身份判断仍可能把部分课堂对话判成 `student`，而 v1.0 金标把 Google 课堂式对话留在 `unknown`。这是已知差异，评测时单独看身份准确率，不要和干预等级混在一起解释。
- 没有 API Key 时不要跑 `--split full`。mock 模式不能代表真实 Gate 质量。

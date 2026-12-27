# Architecture

Cognitive Guard 是用户与主模型之间的独立中间件。一次请求按“评估 → 决策 → 注入 → 生成 → 展示与记录”走完，判断、路由和生成不混在同一个自由文本 Prompt 里。

```text
User input (text / images / files)
  -> Web Demo
    -> FastAPI  /api/v1/chat
      -> Gate Agent          (module 1: structured assessment)
      -> Policy Engine       (module 2: L0–L3 or override)
      -> Prompt Injector     (module 3: per-turn instruction)
      -> Main model client   (module 4: answer, files, images)
      -> State + logs        (module 5)
  -> Reply + badge + rationale + Gate JSON
```

## Module I/O

| Module | Input | Output |
|---|---|---|
| 1 Gate Agent | history + current message, images, files | Gate Decision JSON |
| 2 Policy Engine | Gate Decision + override checkbox | L0–L3, badge, policy reason |
| 3 Prompt Injector | Gate Decision + policy | instruction for the main model |
| 4 API / UI | user message, images, files, guard/raw mode | reply, downloadable files, visible Guard state |
| 5 State / Eval | session events + benchmark | last level / intent / turns, logs, metrics |

Gate 只做结构化评估，不直接回答用户。策略层用确定性规则决定干预等级。主模型负责生成，但每轮都会重新收到当前等级的约束，用来降低多轮对话里的指令漂移。

## Runtime

- 没有 `OPENDEV_API_KEY`，或 `MOCK_MODE=true` 时，应用进入 mock 模式。mock 模式用来检查网页、字段和放行流程，不代表真实判断质量。
- 配置个人 API Key 后，Gate 默认使用 `gpt-4o-mini`，主模型默认使用 `gpt-5.4`，图片生成默认使用 `gpt-image-2`。
- 每位成员只在本地使用自己的 API Key。`.env` 不提交。
- 扫描版或几乎没有可选中文字的 PDF，会把页面渲染成图片，再交给 Gate 和主模型。
- 每个浏览器标签页使用自己的 `session_id`。后端目前只保存该会话最近一次等级、意图和轮次；完整对话历史保存在当前浏览器本地，可从侧边栏恢复。
- 浏览器插件和小模型训练是可选项，不阻塞当前 Web Demo。

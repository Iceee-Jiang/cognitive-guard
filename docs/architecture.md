# Architecture

```text
User
  -> Web Demo / future extension
    -> FastAPI  /api/v1/chat
      -> Gate Agent          (module 1)
      -> Policy Engine       (module 2)
      -> Prompt Injector     (module 3)
      -> Main model client   (module 4)
      -> State + logs        (module 5)
  -> Reply + badge + rationale
```

## Module I/O

| Module | Input | Output |
|---|---|---|
| 1 Gate Agent | history + current message | Gate Decision JSON |
| 2 Policy Engine | Gate Decision + override | L0–L3, badge, reason |
| 3 Prompt Injector | Gate Decision + policy | instruction for main model |
| 4 API / UI | user message, images, and files | reply, downloadable files, and visible Guard state |
| 5 State / Eval | session events + benchmark | logs, metrics |

## Phase 1 runtime

- If `OPENDEV_API_KEY` is missing, the app runs in mock mode.
- Each teammate uses their own API key locally.
- `.env` is never committed.

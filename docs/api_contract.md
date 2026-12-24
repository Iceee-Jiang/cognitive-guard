# API Contract

Base URL: `http://127.0.0.1:8000`

## `GET /api/v1/health`

Returns mock mode, model names, and whether an API key is configured.

## `POST /api/v1/gate/evaluate`

```json
{
  "session_id": "demo-session",
  "message": "可以解释一下分部积分法吗？",
  "history": [{"role": "user", "content": "我正在准备微积分考试。"}]
}
```

Returns a Gate Decision object matching `schemas/gate_decision_schema.json`.

## `POST /api/v1/chat`

```json
{
  "session_id": "demo-session",
  "message": "可以解释一下分部积分法吗？",
  "images": [],
  "history": [],
  "override": false,
  "override_reason": null,
  "mode": "guard"
}

`images` is an optional list of image data URLs or http(s) links.
```

`mode` is `guard` or `raw`.

Response includes `reply`, `gate_decision`, `policy`, `injected_instruction`, `mock_mode`, and `latency_ms`.

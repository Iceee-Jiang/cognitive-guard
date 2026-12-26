# API Contract

Base URL: `http://127.0.0.1:8000`

## `GET /api/v1/health`

Returns mock mode, Gate / main model names, base URL, and whether an API key is configured. Mock mode means the page can run without live model calls.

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
  "files": [],
  "history": [],
  "override": false,
  "override_reason": null,
  "mode": "guard"
}
```

`images` is an optional list of image data URLs or http(s) links.
`files` is an optional list of `{name, mime, data}` objects. `data` is a data URL or plain text. Supported uploads are common text files and PDF. If a PDF has no extractable text, the backend renders its pages as images for the Gate and main model.

`mode` is `guard` or `raw`.

Response includes `reply`, `gate_decision`, `policy`, `injected_instruction`, `mock_mode`, `latency_ms`, `resolved_message`, `files`, and `input_images`.
When the user asks to generate, export, or download a file and the turn is L0 or raw mode, `files` contains downloadable `{name, mime, data}` objects.
When the user asks to summarize the current learning conversation as a PDF, the main model writes the summary and `files` contains `learning-summary.pdf`.

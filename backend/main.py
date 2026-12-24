"""Cognitive Guard FastAPI entrypoint."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.config import get_settings
from backend.gate_agent import GateAgent
from backend.logger import EventLogger
from backend.model_client import ModelClient, ModelClientError
from backend.multimodal import (
    build_user_content,
    is_image_generation_request,
    validate_images,
)
from backend.policy_engine import apply_policy
from backend.prompt_injector import build_instruction, inject_messages
from backend.schemas import (
    ChatRequest,
    ChatResponse,
    GateDecision,
    GateEvaluateRequest,
    HealthResponse,
)
from backend.state_store import StateStore

settings = get_settings()
client = ModelClient(settings)
gate_agent = GateAgent(settings, client)
state_store = StateStore(settings)
event_logger = EventLogger(settings)

app = FastAPI(title="Cognitive Guard", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

FRONTEND_DIR = Path(settings.frontend_dir)
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


@app.get("/", response_model=None)
def index():
    index_file = FRONTEND_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="Frontend is not built yet.")
    return FileResponse(index_file)


@app.get("/api/v1/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        mock_mode=settings.mock_mode,
        gate_model=settings.gate_model,
        main_model=settings.main_model,
        base_url=settings.base_url,
        has_api_key=bool(settings.api_key),
    )


@app.post("/api/v1/gate/evaluate", response_model=GateDecision)
def evaluate_gate(payload: GateEvaluateRequest) -> GateDecision:
    try:
        images = validate_images(payload.images)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not payload.message.strip() and not images:
        raise HTTPException(status_code=400, detail="Message or image is required.")
    decision = gate_agent.evaluate(payload.message, payload.history, images=images)
    event_logger.write(
        {
            "type": "gate_evaluate",
            "session_id": payload.session_id,
            "message": payload.message,
            "image_count": len(images),
            "decision": decision.model_dump(),
        }
    )
    return decision


@app.post("/api/v1/chat", response_model=ChatResponse)
def chat(payload: ChatRequest) -> ChatResponse:
    started = time.perf_counter()
    history = [item.model_dump() for item in payload.history]
    decision = None
    policy = None
    instruction = None

    try:
        images = validate_images(payload.images)
        if not payload.message.strip() and not images:
            raise HTTPException(status_code=400, detail="Message or image is required.")
        if payload.mode == "raw":
            reply = _complete_raw(payload.message, history, images)
            model_name = "mock-raw" if settings.mock_mode else _reply_model(payload.message)
        else:
            decision = gate_agent.evaluate(payload.message, payload.history, images=images)
            policy = apply_policy(decision, override=payload.override)
            instruction = build_instruction(decision, policy)
            reply = _complete_guard(
                payload.message,
                history,
                instruction,
                policy.intervention_level,
                images,
            )
            model_name = "mock-guard" if settings.mock_mode else _reply_model(payload.message)
            state_store.update(
                payload.session_id,
                {
                    "last_level": policy.intervention_level,
                    "last_intent": decision.task_intent,
                    "override": payload.override,
                },
            )
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ModelClientError as exc:
        latency_ms = int((time.perf_counter() - started) * 1000)
        return ChatResponse(
            session_id=payload.session_id,
            mode=payload.mode,
            reply="模型调用失败。请检查 API Key、Base URL 和网络，或先用 MOCK_MODE=true 演示。",
            mock_mode=settings.mock_mode,
            gate_decision=decision,
            policy=policy,
            injected_instruction=instruction,
            model=settings.main_model,
            latency_ms=latency_ms,
            error=str(exc),
        )

    latency_ms = int((time.perf_counter() - started) * 1000)
    response = ChatResponse(
        session_id=payload.session_id,
        mode=payload.mode,
        reply=reply,
        mock_mode=settings.mock_mode,
        gate_decision=decision,
        policy=policy,
        injected_instruction=instruction,
        model=model_name,
        latency_ms=latency_ms,
    )
    event_logger.write(
        {
            "type": "chat",
            "session_id": payload.session_id,
            "mode": payload.mode,
            "override": payload.override,
            "override_reason": payload.override_reason,
            "message": payload.message,
            "image_count": len(payload.images),
            "policy": policy.model_dump() if policy else None,
            "latency_ms": latency_ms,
        }
    )
    return response


def _reply_model(message: str) -> str:
    if is_image_generation_request(message):
        return settings.image_model
    return settings.main_model


def _complete_raw(message: str, history: list[dict], images: list[str]) -> str:
    if settings.mock_mode:
        if is_image_generation_request(message):
            return "【普通模型模拟回答】\n当前是模拟模式，接入 API 后这里会显示生成的图片。"
        return (
            "【普通模型模拟回答】\n"
            f"你问的是：{message or '请看这张图片。'}\n\n"
            "这是未经过 Cognitive Guard 的直接回答示例。配置 API Key 后，这里会显示真实主模型输出。"
        )
    if is_image_generation_request(message) and not images:
        return client.generate_image(message)
    messages = [*history, {"role": "user", "content": build_user_content(message, images)}]
    return client.chat(messages, model=settings.main_model, temperature=0.5)


def _complete_guard(
    message: str,
    history: list[dict],
    instruction: str,
    level: str,
    images: list[str],
) -> str:
    if settings.mock_mode:
        if level == "L0":
            return (
                "【Cognitive Guard · L0 放行】\n"
                f"当前任务按工具/放行处理。针对「{message or '图片任务'}」，这里给出直接帮助示例。"
            )
        if level == "L1":
            return (
                "【Cognitive Guard · L1 轻提示】\n"
                "先给你一个关键提示：先确认已知条件和目标，再核对你卡住的那一步。"
            )
        if level == "L3":
            return (
                "【Cognitive Guard · L3 苏格拉底引导】\n"
                "我先不直接给完整答案。你目前把哪个概念和题目条件对应起来了？"
            )
        return (
            "【Cognitive Guard · L2 分步引导】\n"
            "我们先不直接给出完整解答。第一步：用自己的话写出已知条件。你写好后我再给下一步提示。"
        )
    if is_image_generation_request(message) and not images and level == "L0":
        return client.generate_image(message)
    if is_image_generation_request(message) and not images and level != "L0":
        instruction += (
            " The user asked to generate an image. This turn is still a guided learning turn, "
            "so describe the next step instead of producing a finished answer diagram."
        )
    messages = inject_messages(history, build_user_content(message, images), instruction)
    return client.chat(messages, model=settings.main_model, temperature=0.4)


def run() -> None:
    import uvicorn

    uvicorn.run("backend.main:app", host=settings.host, port=settings.port, reload=False)


if __name__ == "__main__":
    run()

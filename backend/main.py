"""Cognitive Guard FastAPI entrypoint."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from backend.config import get_settings
from backend.gate_agent import GateAgent
from backend.logger import EventLogger
from backend.model_client import ModelClient, ModelClientError
from backend.files import (
    attach_files_to_message,
    build_returned_files,
    collect_file_images,
    is_file_generation_request,
    mock_returned_file,
    validate_files,
)
from backend.pdf_summary import (
    build_summary_prompt,
    encode_pdf_file,
    history_to_transcript,
    is_learning_summary_pdf_request,
    mock_summary_text,
    render_summary_pdf,
)
from backend.multimodal import (
    MAX_IMAGES,
    build_user_content,
    is_image_generation_request,
    validate_images,
)
from backend.knowledge_trace import build_knowledge_trace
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
CLASSMATE_DIST = Path(settings.root_dir) / "frontend" / "classmate-web" / "dist"
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")
if CLASSMATE_DIST.exists():
    app.mount("/v2", StaticFiles(directory=CLASSMATE_DIST, html=True), name="classmate")


@app.get("/", response_model=None)
def index():
    index_file = FRONTEND_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="Frontend is not built yet.")
    return FileResponse(index_file)


@app.get("/v2", response_model=None)
def classmate_index():
    if not CLASSMATE_DIST.exists():
        raise HTTPException(status_code=503, detail="同学界面还没有构建。")
    return RedirectResponse(url="/v2/")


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
        files = validate_files([item.model_dump() for item in payload.files])
        images = _merge_input_images(payload.images, files)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not payload.message.strip() and not images and not files:
        raise HTTPException(status_code=400, detail="Message, image, or file is required.")
    gate_message = attach_files_to_message(payload.message, files, for_gate=True)
    decision = gate_agent.evaluate(gate_message, payload.history, images=images)
    event_logger.write(
        {
            "type": "gate_evaluate",
            "session_id": payload.session_id,
            "message": payload.message,
            "image_count": len(images),
            "file_count": len(files),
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
    resolved_message = payload.message
    returned_files: list[dict] = []
    images: list[str] = []
    knowledge_trace: list[dict[str, str]] | None = None

    try:
        files = validate_files([item.model_dump() for item in payload.files])
        images = _merge_input_images(payload.images, files)
        if not payload.message.strip() and not images and not files:
            raise HTTPException(status_code=400, detail="Message, image, or file is required.")
        resolved_message = attach_files_to_message(payload.message, files)
        gate_message = attach_files_to_message(payload.message, files, for_gate=True)
        if is_learning_summary_pdf_request(payload.message):
            if payload.mode != "raw":
                decision = gate_agent.evaluate(gate_message, payload.history, images=images)
                policy = apply_policy(decision, override=payload.override)
                state_store.update(
                    payload.session_id,
                    {
                        "last_level": policy.intervention_level,
                        "last_intent": decision.task_intent,
                        "override": payload.override,
                    },
                )
            reply, returned_files = _complete_summary_pdf(history)
            model_name = "mock-summary" if settings.mock_mode else settings.main_model
        elif payload.mode == "raw":
            reply = _complete_raw(resolved_message, history, images, payload.message)
            model_name = "mock-raw" if settings.mock_mode else _reply_model(payload.message)
            returned_files = _reply_files(payload.message, reply, allow_files=True)
        else:
            decision = gate_agent.evaluate(gate_message, payload.history, images=images)
            policy = apply_policy(decision, override=payload.override)
            instruction = build_instruction(decision, policy)
            reply = _complete_guard(
                resolved_message,
                history,
                instruction,
                policy.intervention_level,
                images,
                payload.message,
            )
            knowledge_trace = build_knowledge_trace(
                settings,
                client,
                history,
                resolved_message,
                reply,
                decision,
            )
            model_name = "mock-guard" if settings.mock_mode else _reply_model(payload.message)
            returned_files = _reply_files(
                payload.message,
                reply,
                allow_files=policy.intervention_level == "L0",
            )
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
        event_logger.write(
            {
                "type": "chat_error",
                "session_id": payload.session_id,
                "mode": payload.mode,
                "message": payload.message,
                "error": str(exc),
                "latency_ms": latency_ms,
            }
        )
        return ChatResponse(
            session_id=payload.session_id,
            mode=payload.mode,
            reply="模型调用失败。请稍后重试；如果连续失败，再检查 API Key、Base URL 和网络。",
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
        resolved_message=resolved_message,
        files=returned_files,
        input_images=images,
        knowledge_trace=knowledge_trace,
    )
    event_logger.write(
        {
            "type": "chat",
            "session_id": payload.session_id,
            "mode": payload.mode,
            "override": payload.override,
            "override_reason": payload.override_reason,
            "message": payload.message,
            "image_count": len(images),
            "file_count": len(payload.files),
            "policy": policy.model_dump() if policy else None,
            "latency_ms": latency_ms,
        }
    )
    return response


def _merge_input_images(user_images: list[str], files: list[dict]) -> list[str]:
    merged = [*collect_file_images(files), *(user_images or [])]
    return validate_images(merged[:MAX_IMAGES])


def _reply_model(message: str) -> str:
    if is_image_generation_request(message):
        return settings.image_model
    return settings.main_model


def _complete_raw(
    message: str,
    history: list[dict],
    images: list[str],
    original_message: str = "",
) -> str:
    request_text = original_message or message
    if settings.mock_mode:
        if is_image_generation_request(request_text):
            return "【普通模型模拟回答】\n当前是模拟模式，接入 API 后这里会显示生成的图片。"
        if is_file_generation_request(request_text):
            return "【普通模型模拟回答】\n当前是模拟模式，接入 API 后这里会返回可下载文件。"
        return (
            "【普通模型模拟回答】\n"
            f"你问的是：{message or '请看这张图片。'}\n\n"
            "这是未经过 Cognitive Guard 的直接回答示例。配置 API Key 后，这里会显示真实主模型输出。"
        )
    if is_image_generation_request(request_text) and not images:
        return client.generate_image(request_text)
    prompt = message
    if is_file_generation_request(request_text):
        prompt = (
            f"{message}\n\n"
            "请把要返回的完整文件内容放进一个 Markdown 代码块，并保持可直接保存。"
        )
    messages = [*history, {"role": "user", "content": build_user_content(prompt, images)}]
    return client.chat(messages, model=settings.main_model, temperature=0.5)


def _complete_guard(
    message: str,
    history: list[dict],
    instruction: str,
    level: str,
    images: list[str],
    original_message: str = "",
) -> str:
    if settings.mock_mode:
        if level == "L0":
            return (
                "【Cognitive Guard · L0 放行】\n"
                f"当前任务按工具/放行处理。针对「{original_message or message or '图片任务'}」，这里给出直接帮助示例。"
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
    request_text = original_message or message
    if is_image_generation_request(request_text) and not images and level == "L0":
        return client.generate_image(request_text)
    if is_image_generation_request(request_text) and not images and level != "L0":
        instruction += (
            " The user asked to generate an image. This turn is still a guided learning turn, "
            "so describe the next step instead of producing a finished answer diagram."
        )
    prompt = message
    if is_file_generation_request(request_text) and level == "L0":
        prompt = (
            f"{message}\n\n"
            "请把要返回的完整文件内容放进一个 Markdown 代码块，并保持可直接保存。"
        )
    elif is_file_generation_request(request_text) and level != "L0":
        instruction += (
            " The user asked for a downloadable file. This turn is still guided, "
            "so do not provide a complete finished file."
        )
    messages = inject_messages(history, build_user_content(prompt, images), instruction)
    return client.chat(messages, model=settings.main_model, temperature=0.4)


def _reply_files(message: str, reply: str, *, allow_files: bool) -> list[dict]:
    if not allow_files or not is_file_generation_request(message):
        return []
    if settings.mock_mode:
        return mock_returned_file(message)
    return build_returned_files(message, reply)


def _complete_summary_pdf(history: list[dict]) -> tuple[str, list[dict]]:
    transcript = history_to_transcript(history)
    if not transcript:
        return "当前还没有可总结的学习对话。先聊几轮，再生成总结 PDF。", []
    if settings.mock_mode:
        summary = mock_summary_text(transcript)
    else:
        summary = client.chat(
            [
                {
                    "role": "system",
                    "content": (
                        "You write concise Chinese study summaries of an existing conversation. "
                        "Do not add complete solutions that were not already given."
                    ),
                },
                {"role": "user", "content": build_summary_prompt(transcript)},
            ],
            model=settings.main_model,
            temperature=0.3,
        )
    pdf_bytes = render_summary_pdf("学习对话总结", summary)
    reply = "已根据当前学习对话生成总结 PDF，可直接下载。\n\n" + summary
    return reply, [encode_pdf_file("learning-summary.pdf", pdf_bytes)]


def run() -> None:
    import uvicorn

    uvicorn.run("backend.main:app", host=settings.host, port=settings.port, reload=False)


if __name__ == "__main__":
    run()

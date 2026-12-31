"""Pydantic models for API requests, Gate decisions, and policy results."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


Role = Literal["user", "assistant", "system"]
StudentStatus = Literal["student", "non_student", "unknown"]
LearningContext = Literal["explicit", "inferred", "absent"]
TaskIntent = Literal[
    "learning", "verification", "debugging", "creation", "information", "other"
]
KnowledgeState = Literal["mastered", "partial", "confused", "unknown"]
InterventionLevel = Literal["L0", "L1", "L2", "L3"]
OverrideState = Literal["none", "requested", "accepted"]
ChatMode = Literal["guard", "raw"]


class ChatMessage(BaseModel):
    role: Role
    content: str | list[dict[str, Any]]


class GateDecision(BaseModel):
    explicit_student_status: StudentStatus = "unknown"
    student_probability: float = Field(default=0.4, ge=0.0, le=1.0)
    learning_context: LearningContext = "absent"
    task_intent: TaskIntent = "other"
    knowledge_state: KnowledgeState = "unknown"
    is_learning_mode: bool = False
    mastery_level: float = Field(default=0.0, ge=0.0, le=1.0)
    intervention_level: InterventionLevel = "L1"
    should_guide: bool = False
    checkpoint_question: str = ""
    rationale: str = ""
    confidence: float = Field(default=0.4, ge=0.0, le=1.0)
    evidence: list[str] = Field(default_factory=list)
    fallback_used: bool = False


class PolicyResult(BaseModel):
    intervention_level: InterventionLevel
    should_guide: bool
    policy_reason: str
    override_allowed: bool = True
    override_applied: bool = False
    badge_label: str
    badge_tone: Literal["pass", "hint", "guide", "socratic"]


class UploadedFile(BaseModel):
    name: str
    mime: str = "text/plain"
    data: str


class ReturnedFile(BaseModel):
    name: str
    mime: str
    data: str


class ChatRequest(BaseModel):
    session_id: str = "demo-session"
    message: str = ""
    images: list[str] = Field(default_factory=list)
    files: list[UploadedFile] = Field(default_factory=list)
    history: list[ChatMessage] = Field(default_factory=list)
    override: bool = False
    override_reason: str | None = None
    mode: ChatMode = "guard"


class GateEvaluateRequest(BaseModel):
    session_id: str = "demo-session"
    message: str = ""
    images: list[str] = Field(default_factory=list)
    files: list[UploadedFile] = Field(default_factory=list)
    history: list[ChatMessage] = Field(default_factory=list)


class ChatResponse(BaseModel):
    session_id: str
    mode: ChatMode
    reply: str
    mock_mode: bool
    gate_decision: GateDecision | None = None
    policy: PolicyResult | None = None
    injected_instruction: str | None = None
    model: str
    latency_ms: int
    error: str | None = None
    resolved_message: str | None = None
    files: list[ReturnedFile] = Field(default_factory=list)
    input_images: list[str] = Field(default_factory=list)
    knowledge_trace: list[dict[str, str]] | None = None


class HealthResponse(BaseModel):
    status: str
    mock_mode: bool
    gate_model: str
    main_model: str
    base_url: str
    has_api_key: bool


class ErrorResponse(BaseModel):
    error: str
    detail: Any | None = None

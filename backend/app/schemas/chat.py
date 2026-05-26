from pydantic import BaseModel

from app.schemas.document import KnowledgeSource


class ChatRequest(BaseModel):
    question: str


class GuardrailInfo(BaseModel):
    stage: str
    passed: bool
    risk_level: str
    action: str
    reason: str
    message: str


class ChatResponse(BaseModel):
    conversation_id: int
    answer: str
    confidence: float
    need_ticket: bool
    ticket_id: int | None = None
    latency_ms: int
    sources: list[KnowledgeSource]
    guardrail: GuardrailInfo


class FeedbackRequest(BaseModel):
    conversation_id: int
    resolved: bool
    comment: str | None = None

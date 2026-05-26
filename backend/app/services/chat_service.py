import json
from time import perf_counter

from sqlalchemy.orm import Session

from app.agents.support_agent import SupportAgent
from app.models.models import Conversation, RetrievalLog, User
from app.schemas.document import KnowledgeSource
from app.services.guardrail_service import (
    GuardrailDecision,
    enforce_answer_guardrail,
    select_final_guardrail,
    validate_retrieval_result,
    validate_user_input,
)
from app.services.ticket_service import create_or_get_ticket_with_guardrail


RETRIEVAL_TOP_K = 8


def ask_question(db: Session, current_user: User, question: str) -> dict:
    started = perf_counter()
    input_decision = validate_user_input(question)

    if input_decision.action in {"block", "ask_rewrite", "ask_more_info"}:
        return _store_and_respond(
            db=db,
            current_user=current_user,
            question=question,
            answer=input_decision.message,
            confidence=0.0,
            latency_ms=int((perf_counter() - started) * 1000),
            sources=[],
            guardrail=input_decision,
            ticket=None,
        )

    if input_decision.action == "fallback_to_ticket":
        return _store_ticket_guardrail_response(db, current_user, question, input_decision, started)

    agent_result = SupportAgent(db).run(question, top_k=RETRIEVAL_TOP_K)
    sources = agent_result.sources
    matched_chunks = agent_result.matched_chunks
    confidence = agent_result.confidence
    retrieval_decision = validate_retrieval_result(len(sources), confidence)

    if retrieval_decision.action == "fallback_to_ticket":
        answer = retrieval_decision.message
        output_decision = GuardrailDecision(
            stage="output",
            passed=False,
            risk_level=retrieval_decision.risk_level,
            action="fallback_to_ticket",
            reason="retrieval_guardrail_applied",
            message="由于检索依据不足，系统已阻止无依据回答。",
        )
    else:
        answer = agent_result.answer
        if retrieval_decision.action == "caution":
            answer = f"{retrieval_decision.message}\n\n{answer}"
        answer, output_decision = enforce_answer_guardrail(question, answer, has_sources=bool(sources))

    latency_ms = int((perf_counter() - started) * 1000)

    conversation = Conversation(
        user_id=current_user.id,
        question=question,
        ai_answer=answer,
        confidence=confidence,
        latency_ms=latency_ms,
    )
    db.add(conversation)
    db.flush()

    source_ids = [chunk.id for chunk, _, _ in matched_chunks]
    scores = [round(score, 4) for _, score, _ in matched_chunks]
    embedding_provider = agent_result.embedding_provider

    for chunk, score, rank in matched_chunks:
        db.add(
            RetrievalLog(
                conversation_id=conversation.id,
                chunk_id=chunk.id,
                query=question,
                top_k=RETRIEVAL_TOP_K,
                source_ids=json.dumps(source_ids, ensure_ascii=False),
                scores=json.dumps(scores, ensure_ascii=False),
                embedding_provider=embedding_provider,
                latency_ms=latency_ms,
                score=score,
                rank=rank,
            )
        )

    ticket = None
    ticket_decision: GuardrailDecision | None = None
    if output_decision.action == "fallback_to_ticket" or retrieval_decision.action == "fallback_to_ticket":
        ticket, ticket_decision = create_or_get_ticket_with_guardrail(
            db,
            conversation,
            description=_build_guardrail_ticket_description(conversation, confidence, answer),
        )

    final_guardrail = select_final_guardrail(
        ticket_decision or output_decision,
        output_decision,
        retrieval_decision,
        input_decision,
    )
    conversation.guardrail_stage = final_guardrail.stage
    conversation.guardrail_action = final_guardrail.action
    conversation.guardrail_reason = final_guardrail.reason
    conversation.guardrail_risk_level = final_guardrail.risk_level

    db.commit()
    db.refresh(conversation)

    return {
        "conversation_id": conversation.id,
        "answer": answer,
        "confidence": round(confidence, 4),
        "need_ticket": ticket is not None or final_guardrail.action == "fallback_to_ticket",
        "ticket_id": ticket.id if ticket else None,
        "latency_ms": latency_ms,
        "sources": [source.model_dump() for source in sources],
        "guardrail": final_guardrail.to_dict(),
    }


def _store_ticket_guardrail_response(
    db: Session,
    current_user: User,
    question: str,
    guardrail: GuardrailDecision,
    started: float,
) -> dict:
    latency_ms = int((perf_counter() - started) * 1000)
    conversation = Conversation(
        user_id=current_user.id,
        question=question,
        ai_answer=guardrail.message,
        confidence=0.0,
        latency_ms=latency_ms,
        guardrail_stage=guardrail.stage,
        guardrail_action=guardrail.action,
        guardrail_reason=guardrail.reason,
        guardrail_risk_level=guardrail.risk_level,
    )
    db.add(conversation)
    db.flush()

    ticket, ticket_decision = create_or_get_ticket_with_guardrail(
        db,
        conversation,
        description=_build_guardrail_ticket_description(conversation, 0.0, guardrail.message),
    )
    final_guardrail = select_final_guardrail(ticket_decision, guardrail)
    conversation.guardrail_stage = final_guardrail.stage
    conversation.guardrail_action = final_guardrail.action
    conversation.guardrail_reason = final_guardrail.reason
    conversation.guardrail_risk_level = final_guardrail.risk_level

    db.commit()
    db.refresh(conversation)

    return {
        "conversation_id": conversation.id,
        "answer": guardrail.message,
        "confidence": 0.0,
        "need_ticket": True,
        "ticket_id": ticket.id,
        "latency_ms": latency_ms,
        "sources": [],
        "guardrail": final_guardrail.to_dict(),
    }


def _store_and_respond(
    db: Session,
    current_user: User,
    question: str,
    answer: str,
    confidence: float,
    latency_ms: int,
    sources: list[KnowledgeSource],
    guardrail: GuardrailDecision,
    ticket,
) -> dict:
    conversation = Conversation(
        user_id=current_user.id,
        question=question,
        ai_answer=answer,
        confidence=confidence,
        latency_ms=latency_ms,
        guardrail_stage=guardrail.stage,
        guardrail_action=guardrail.action,
        guardrail_reason=guardrail.reason,
        guardrail_risk_level=guardrail.risk_level,
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)

    return {
        "conversation_id": conversation.id,
        "answer": answer,
        "confidence": round(confidence, 4),
        "need_ticket": False,
        "ticket_id": ticket.id if ticket else None,
        "latency_ms": latency_ms,
        "sources": [source.model_dump() for source in sources],
        "guardrail": guardrail.to_dict(),
    }


def _build_guardrail_ticket_description(conversation: Conversation, confidence: float, answer: str) -> str:
    return (
        "系统触发动态防护栏并自动转人工。\n"
        f"问题：{conversation.question}\n"
        f"最高相似度：{round(confidence, 4)}\n"
        f"AI答复：{answer}"
    )

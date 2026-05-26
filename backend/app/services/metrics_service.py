from sqlalchemy import distinct, func
from sqlalchemy.orm import Session

from app.models.models import Conversation, FeedbackLog, RetrievalLog, Ticket


def _rate(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return round(numerator / denominator, 4)


def get_overview(db: Session) -> dict:
    total_conversations = db.query(func.count(Conversation.id)).scalar() or 0
    total_tickets = db.query(func.count(Ticket.id)).scalar() or 0
    resolved_tickets = db.query(func.count(Ticket.id)).filter(Ticket.status == "resolved").scalar() or 0

    total_feedbacks = db.query(func.count(FeedbackLog.id)).scalar() or 0
    ai_resolved = db.query(func.count(FeedbackLog.id)).filter(FeedbackLog.resolved.is_(True)).scalar() or 0

    hit_conversations = db.query(func.count(distinct(RetrievalLog.conversation_id))).scalar() or 0
    avg_latency = db.query(func.avg(Conversation.latency_ms)).scalar() or 0

    return {
        "total_conversations": total_conversations,
        "total_tickets": total_tickets,
        "resolved_tickets": resolved_tickets,
        "ai_resolve_rate": _rate(ai_resolved, total_feedbacks),
        "transfer_rate": _rate(total_tickets, total_conversations),
        "ticket_resolve_rate": _rate(resolved_tickets, total_tickets),
        "knowledge_hit_rate": _rate(hit_conversations, total_conversations),
        "avg_latency_ms": int(avg_latency),
    }


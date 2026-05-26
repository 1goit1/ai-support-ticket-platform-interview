from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.models import Conversation, FeedbackLog, Ticket, User
from app.services.guardrail_service import GuardrailDecision, find_reusable_ticket


VALID_STATUSES = {"pending", "processing", "resolved", "closed"}
VALID_PRIORITIES = {"low", "medium", "high"}
CATEGORY_KEYWORDS = {
    "wifi": ["wifi", "wi-fi", "网络", "联网", "离线", "配网", "连接"],
    "charging": ["充电", "电池", "电量", "底座灯", "充不上"],
    "dock": ["回充", "充电座", "基站", "找不到", "返回"],
    "brush": ["滚刷", "边刷", "主刷", "卡住", "缠绕"],
    "water": ["拖地", "水箱", "出水", "漏水", "抹布"],
    "warranty": ["保修", "维修", "换新", "售后", "质保"],
}


def classify_issue(text: str) -> str:
    lowered = text.lower()
    for category, keywords in CATEGORY_KEYWORDS.items():
        if any(keyword in lowered for keyword in keywords):
            return category
    return "other"


def priority_for_category(category: str) -> str:
    if category in {"charging", "water"}:
        return "high"
    if category in {"wifi", "dock", "brush"}:
        return "medium"
    return "low"


def create_or_get_ticket(
    db: Session,
    conversation: Conversation,
    description: str | None = None,
) -> Ticket:
    ticket, _ = create_or_get_ticket_with_guardrail(db, conversation, description=description)
    return ticket


def create_or_get_ticket_with_guardrail(
    db: Session,
    conversation: Conversation,
    description: str | None = None,
) -> tuple[Ticket, GuardrailDecision]:
    reusable_ticket, guardrail = find_reusable_ticket(db, conversation)
    if reusable_ticket:
        return reusable_ticket, guardrail

    category = classify_issue(conversation.question)
    ticket = Ticket(
        user_id=conversation.user_id,
        conversation_id=conversation.id,
        title=conversation.question[:60],
        description=description or conversation.question,
        ai_answer=conversation.ai_answer,
        category=category,
        priority=priority_for_category(category),
        status="pending",
    )
    db.add(ticket)
    db.flush()
    return ticket, guardrail


def submit_feedback(db: Session, current_user: User, conversation_id: int, resolved: bool, comment: str | None) -> dict:
    conversation = db.get(Conversation, conversation_id)
    if not conversation or conversation.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")

    feedback = FeedbackLog(
        conversation_id=conversation.id,
        user_id=current_user.id,
        resolved=resolved,
        comment=comment,
    )
    db.add(feedback)

    ticket = None
    if not resolved:
        ticket = create_or_get_ticket(
            db,
            conversation,
            description=comment or conversation.question,
        )

    db.commit()
    if ticket:
        db.refresh(ticket)

    return {"feedback_id": feedback.id, "ticket_id": ticket.id if ticket else None}


def list_my_tickets(db: Session, current_user: User) -> list[Ticket]:
    return db.query(Ticket).filter(Ticket.user_id == current_user.id).order_by(Ticket.updated_at.desc()).all()


def list_all_tickets(db: Session) -> list[Ticket]:
    return db.query(Ticket).order_by(Ticket.updated_at.desc()).all()


def get_ticket_for_user(db: Session, ticket_id: int, current_user: User) -> Ticket:
    ticket = db.get(Ticket, ticket_id)
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    if current_user.role != "admin" and ticket.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No permission for this ticket")
    return ticket


def update_ticket(db: Session, ticket: Ticket, status_value: str | None, priority: str | None, category: str | None) -> Ticket:
    if status_value:
        if status_value not in VALID_STATUSES:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid ticket status")
        ticket.status = status_value
    if priority:
        if priority not in VALID_PRIORITIES:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid ticket priority")
        ticket.priority = priority
    if category:
        ticket.category = category
    ticket.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(ticket)
    return ticket


def reply_ticket(db: Session, ticket: Ticket, reply: str, status_value: str) -> Ticket:
    if status_value not in VALID_STATUSES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid ticket status")
    ticket.admin_reply = reply
    ticket.status = status_value
    ticket.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(ticket)
    return ticket

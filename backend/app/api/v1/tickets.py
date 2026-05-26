from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_admin
from app.db.session import get_db
from app.models.models import User
from app.schemas.common import success
from app.schemas.ticket import TicketRead, TicketReply, TicketUpdate
from app.services.ticket_service import get_ticket_for_user, list_all_tickets, list_my_tickets, reply_ticket, update_ticket


router = APIRouter()


@router.get("/my")
def my_tickets(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    items = [TicketRead.model_validate(ticket).model_dump() for ticket in list_my_tickets(db, current_user)]
    return success(items)


@router.get("")
def tickets(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    items = [TicketRead.model_validate(ticket).model_dump() for ticket in list_all_tickets(db)]
    return success(items)


@router.get("/{ticket_id}")
def ticket_detail(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ticket = get_ticket_for_user(db, ticket_id, current_user)
    return success(TicketRead.model_validate(ticket).model_dump())


@router.patch("/{ticket_id}")
def patch_ticket(
    ticket_id: int,
    payload: TicketUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    ticket = get_ticket_for_user(db, ticket_id, _)
    updated = update_ticket(db, ticket, payload.status, payload.priority, payload.category)
    return success(TicketRead.model_validate(updated).model_dump())


@router.post("/{ticket_id}/reply")
def ticket_reply(
    ticket_id: int,
    payload: TicketReply,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    ticket = get_ticket_for_user(db, ticket_id, _)
    updated = reply_ticket(db, ticket, payload.reply, payload.status)
    return success(TicketRead.model_validate(updated).model_dump())


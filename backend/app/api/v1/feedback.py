from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.models import User
from app.schemas.chat import FeedbackRequest
from app.schemas.common import success
from app.services.ticket_service import submit_feedback


router = APIRouter()


@router.post("")
def feedback(
    payload: FeedbackRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return success(submit_feedback(db, current_user, payload.conversation_id, payload.resolved, payload.comment))


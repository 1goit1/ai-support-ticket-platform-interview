from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.models import User
from app.schemas.chat import ChatRequest
from app.schemas.common import success
from app.services.chat_service import ask_question


router = APIRouter()


@router.post("")
def chat(payload: ChatRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return success(ask_question(db, current_user, payload.question))


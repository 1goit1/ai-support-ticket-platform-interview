from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import require_admin
from app.db.session import get_db
from app.models.models import User
from app.schemas.common import success
from app.services.metrics_service import get_overview


router = APIRouter()


@router.get("/overview")
def overview(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    return success(get_overview(db))


from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from app.core.security import require_admin
from app.db.session import get_db
from app.models.models import User
from app.schemas.common import success
from app.schemas.document import DocumentRead
from app.services.document_service import list_documents, upload_and_index_document


router = APIRouter()


@router.post("/upload")
def upload_document(
    file: UploadFile = File(...),
    title: str = Form(...),
    doc_type: str = Form("faq"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    document = upload_and_index_document(db, file, title, doc_type, current_user.id)
    return success(DocumentRead.model_validate(document).model_dump())


@router.get("")
def documents(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    items = [DocumentRead.model_validate(item).model_dump() for item in list_documents(db)]
    return success(items)


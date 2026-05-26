import shutil
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.models import Document, KnowledgeChunk
from app.rag.splitter import split_text
from app.rag.vector_store import get_vector_store
from app.utils.file_parser import parse_document


SUPPORTED_SUFFIXES = {".txt", ".md", ".markdown", ".pdf"}


def list_documents(db: Session) -> list[Document]:
    return db.query(Document).order_by(Document.created_at.desc()).all()


def upload_and_index_document(
    db: Session,
    file: UploadFile,
    title: str,
    doc_type: str,
    uploaded_by: int,
) -> Document:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only txt, md and pdf files are supported")

    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{uuid4().hex}_{Path(file.filename or 'document').name}"
    file_path = upload_dir / safe_name

    with file_path.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    document = Document(
        title=title,
        file_name=file.filename or safe_name,
        file_path=str(file_path),
        doc_type=doc_type,
        status="pending",
        uploaded_by=uploaded_by,
    )
    db.add(document)
    db.flush()

    try:
        text = parse_document(str(file_path))
        chunks = split_text(text)
        if not chunks:
            raise ValueError("No readable text was extracted from the document")

        vector_ids: list[str] = []
        vector_documents: list[str] = []
        metadatas: list[dict[str, int | str]] = []

        for index, content in enumerate(chunks):
            vector_id = f"doc-{document.id}-chunk-{index}-{uuid4().hex[:8]}"
            chunk = KnowledgeChunk(
                document_id=document.id,
                content=content,
                vector_id=vector_id,
                chunk_index=index,
            )
            db.add(chunk)
            db.flush()

            vector_ids.append(vector_id)
            vector_documents.append(content)
            metadatas.append({"chunk_id": chunk.id, "document_id": document.id, "title": document.title})

        get_vector_store().add_chunks(vector_ids, vector_documents, metadatas)
        document.status = "indexed"
        db.commit()
        db.refresh(document)
        return document
    except Exception as exc:
        document.status = "failed"
        db.commit()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Document indexing failed: {exc}") from exc


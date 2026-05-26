from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DocumentRead(BaseModel):
    id: int
    title: str
    file_name: str
    doc_type: str
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class KnowledgeSource(BaseModel):
    chunk_id: int
    document_id: int
    document_title: str
    score: float
    rank: int
    preview: str


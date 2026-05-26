from datetime import datetime

from pydantic import BaseModel, ConfigDict


class TicketRead(BaseModel):
    id: int
    user_id: int
    conversation_id: int
    title: str
    description: str
    ai_answer: str
    category: str
    priority: str
    status: str
    admin_reply: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TicketUpdate(BaseModel):
    status: str | None = None
    priority: str | None = None
    category: str | None = None


class TicketReply(BaseModel):
    reply: str
    status: str = "resolved"


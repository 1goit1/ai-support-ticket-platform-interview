from pydantic import BaseModel


class MetricsOverview(BaseModel):
    total_conversations: int
    total_tickets: int
    resolved_tickets: int
    ai_resolve_rate: float
    transfer_rate: float
    ticket_resolve_rate: float
    knowledge_hit_rate: float
    avg_latency_ms: int


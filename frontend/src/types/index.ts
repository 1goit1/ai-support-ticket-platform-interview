export type UserRole = "user" | "admin";

export interface CurrentUser {
  id: number;
  username: string;
  role: UserRole;
}

export interface KnowledgeSource {
  chunk_id: number;
  document_id: number;
  document_title: string;
  score: number;
  rank: number;
  preview: string;
}

export interface GuardrailInfo {
  stage: string;
  passed: boolean;
  risk_level: "low" | "medium" | "high";
  action: string;
  reason: string;
  message: string;
}

export interface ChatResult {
  conversation_id: number;
  answer: string;
  confidence: number;
  need_ticket: boolean;
  ticket_id?: number | null;
  latency_ms: number;
  sources: KnowledgeSource[];
  guardrail: GuardrailInfo;
}

export interface Ticket {
  id: number;
  user_id: number;
  conversation_id: number;
  title: string;
  description: string;
  ai_answer: string;
  category: string;
  priority: string;
  status: string;
  admin_reply: string | null;
  created_at: string;
  updated_at: string;
}

export interface DocumentItem {
  id: number;
  title: string;
  file_name: string;
  doc_type: string;
  status: string;
  created_at: string;
}

export interface MetricsOverview {
  total_conversations: number;
  total_tickets: number;
  resolved_tickets: number;
  ai_resolve_rate: number;
  transfer_rate: number;
  ticket_resolve_rate: number;
  knowledge_hit_rate: number;
  avg_latency_ms: number;
}

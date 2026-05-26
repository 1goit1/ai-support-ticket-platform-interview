import type { ChatResult, CurrentUser, DocumentItem, MetricsOverview, Ticket } from "../types";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";
const TOKEN_KEY = "support_platform_token";

interface ApiEnvelope<T> {
  code: number;
  message: string;
  data: T;
}

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string) {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken() {
  localStorage.removeItem(TOKEN_KEY);
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  const token = getToken();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (options.body && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${API_BASE_URL}${path}`, { ...options, headers });
  const payload = (await response.json()) as ApiEnvelope<T>;
  if (!response.ok || payload.code !== 0) {
    throw new Error(payload.message || "请求失败");
  }
  return payload.data;
}

export async function login(username: string, password: string) {
  return request<{ access_token: string; username: string; role: string }>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ username, password })
  });
}

export async function getMe() {
  return request<CurrentUser>("/auth/me");
}

export async function uploadDocument(file: File, title: string, docType: string) {
  const form = new FormData();
  form.append("file", file);
  form.append("title", title);
  form.append("doc_type", docType);
  return request<DocumentItem>("/documents/upload", {
    method: "POST",
    body: form
  });
}

export async function getDocuments() {
  return request<DocumentItem[]>("/documents");
}

export async function askQuestion(question: string) {
  return request<ChatResult>("/chat", {
    method: "POST",
    body: JSON.stringify({ question })
  });
}

export async function submitFeedback(conversationId: number, resolved: boolean, comment?: string) {
  return request<{ feedback_id: number; ticket_id: number | null }>("/feedback", {
    method: "POST",
    body: JSON.stringify({ conversation_id: conversationId, resolved, comment })
  });
}

export async function getMyTickets() {
  return request<Ticket[]>("/tickets/my");
}

export async function getTickets() {
  return request<Ticket[]>("/tickets");
}

export async function getTicket(id: number) {
  return request<Ticket>(`/tickets/${id}`);
}

export async function updateTicket(id: number, payload: Partial<Pick<Ticket, "status" | "priority" | "category">>) {
  return request<Ticket>(`/tickets/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload)
  });
}

export async function replyTicket(id: number, reply: string, status = "resolved") {
  return request<Ticket>(`/tickets/${id}/reply`, {
    method: "POST",
    body: JSON.stringify({ reply, status })
  });
}

export async function getMetricsOverview() {
  return request<MetricsOverview>("/metrics/overview");
}


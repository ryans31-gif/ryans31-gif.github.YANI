import type { Conversation, Message, Project, Session } from "@/shared/types/api";
import { vi } from "vitest";

export const session: Session = { subject: "11111111-1111-1111-1111-111111111111", roles: ["member"], permissions: [] };

export const project: Project = {
  id: "project-1", owner_id: session.subject, name: "Yani Platform", description: "A professional engineering workspace", problem_statement: "Engineering context is fragmented", intended_users: "Software teams", requirements: "Keep the architecture modular", decisions: null, risks: null, technology_stack: ["React", "FastAPI", "PostgreSQL"], stage: "building", status: "active", learning_mode: true, conversation_count: 2, recent_conversation_id: "conversation-1", recent_conversation_title: "Architecture review", recommended_next_action: "Continue your latest engineering conversation", created_at: "2026-07-17T08:00:00Z", updated_at: "2026-07-17T10:00:00Z",
};

export const conversations: Conversation[] = [
  { id: "conversation-1", project_id: project.id, created_by_id: session.subject, title: "Architecture review", status: "active", created_at: "2026-07-17T08:00:00Z", updated_at: "2026-07-17T10:00:00Z" },
  { id: "conversation-2", project_id: project.id, created_by_id: session.subject, title: "Database strategy", status: "active", created_at: "2026-07-17T09:00:00Z", updated_at: "2026-07-17T11:00:00Z" },
];

export const messages: Message[] = [
  { id: "message-1", conversation_id: "conversation-1", role: "user", content: "Review this architecture", status: "completed", model_name: null, provider_name: null, input_token_count: null, output_token_count: null, error_message: null, created_at: "2026-07-17T10:00:00Z", updated_at: "2026-07-17T10:00:00Z" },
  { id: "message-2", conversation_id: "conversation-1", role: "assistant", content: "## Recommendation\nKeep the gateway boundary.", status: "completed", model_name: "mock-engineer-v1", provider_name: "mock", input_token_count: 12, output_token_count: 8, error_message: null, created_at: "2026-07-17T10:01:00Z", updated_at: "2026-07-17T10:01:00Z" },
];

export function jsonResponse(data: unknown, status = 200): Response {
  return new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json" } });
}

export function requestUrl(input: RequestInfo | URL): string {
  if (typeof input === "string") return input;
  return input instanceof URL ? input.href : input.url;
}

export function fetchMock(
  handler: (url: string, init?: RequestInit) => Response | Promise<Response>,
) {
  return vi.fn((input: RequestInfo | URL, init?: RequestInit) =>
    Promise.resolve(handler(requestUrl(input), init)),
  );
}

export function authenticate(): void {
  sessionStorage.setItem("yani.session-token", "test-access-token");
}

export function visit(path: string): void {
  window.history.replaceState({}, "", path);
}

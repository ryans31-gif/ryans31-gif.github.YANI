import { apiRequest } from "@/shared/api/http-client";
import type { ChatResponse, Conversation, Message } from "@/shared/types/api";

export const chatApi = {
  createConversation: (projectId: string, title: string) =>
    apiRequest<Conversation>("/conversations", {
      method: "POST",
      body: { project_id: projectId, title },
    }),
  messages: (conversationId: string) =>
    apiRequest<Message[]>(`/conversations/${conversationId}/messages`, { method: "GET" }),
  send: (conversationId: string, content: string, signal?: AbortSignal) =>
    apiRequest<ChatResponse>("/chat", {
      method: "POST",
      body: { conversation_id: conversationId, content },
      signal,
      timeoutMs: 90_000,
    }),
  rename: (conversationId: string, title: string) =>
    apiRequest<Conversation>(`/conversations/${conversationId}`, {
      method: "PATCH",
      body: { title },
    }),
};

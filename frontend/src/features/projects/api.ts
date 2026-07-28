import { apiRequest } from "@/shared/api/http-client";
import type { Conversation, Project, ProjectInput } from "@/shared/types/api";

export const projectApi = {
  list: () => apiRequest<Project[]>("/projects", { method: "GET" }),
  get: (id: string, signal?: AbortSignal) => apiRequest<Project>(`/projects/${id}`, { method: "GET", signal }),
  create: (input: ProjectInput) => apiRequest<Project>("/projects", { method: "POST", body: input }),
  archive: (id: string) => apiRequest<Project>(`/projects/${id}`, { method: "PATCH", body: { status: "archived" } }),
  conversations: (id: string) => apiRequest<Conversation[]>(`/projects/${id}/conversations`, { method: "GET" }),
};

import { getJson, apiRequest } from "@/shared/api/http-client";
import type { AgentDefinition, AgentTask, OrchestrationEvent, OrchestrationRun, UnifiedAgentResult } from "@/shared/types/api";

export function listAgents() { return getJson<AgentDefinition[]>("/api/v1/agents"); }
export function listOrchestrations(projectId?: string) { return getJson<OrchestrationRun[]>(projectId ? `/api/v1/orchestrations?project_id=${encodeURIComponent(projectId)}` : "/api/v1/orchestrations"); }
export function createOrchestration(payload: { project_id: string; title: string; objective: string; mode: string; maximum_concurrent_agents: number }) { return apiRequest<OrchestrationRun>("/api/v1/orchestrations", { method: "POST", body: payload }); }
export function startOrchestration(id: string) { return apiRequest<OrchestrationRun>(`/api/v1/orchestrations/${id}/start`, { method: "POST" }); }
export function approveOrchestration(id: string) { return apiRequest<OrchestrationRun>(`/api/v1/orchestrations/${id}/approve`, { method: "POST" }); }
export function requestChanges(id: string, feedback: string) { return apiRequest<OrchestrationRun>(`/api/v1/orchestrations/${id}/request-changes`, { method: "POST", body: { feedback } }); }
export function pauseOrchestration(id: string) { return apiRequest<OrchestrationRun>(`/api/v1/orchestrations/${id}/pause`, { method: "POST" }); }
export function resumeOrchestration(id: string) { return apiRequest<OrchestrationRun>(`/api/v1/orchestrations/${id}/resume`, { method: "POST" }); }
export function cancelOrchestration(id: string) { return apiRequest<OrchestrationRun>(`/api/v1/orchestrations/${id}/cancel`, { method: "POST" }); }
export function listTasks(id: string) { return getJson<AgentTask[]>(`/api/v1/orchestrations/${id}/tasks`); }
export function getResult(id: string) { return getJson<UnifiedAgentResult | null>(`/api/v1/orchestrations/${id}/results`); }
export function getEvents(id: string) { return getJson<OrchestrationEvent[]>(`/api/v1/orchestrations/${id}/events`); }

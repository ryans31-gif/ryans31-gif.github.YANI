import { apiRequest, getJson } from "@/shared/api/http-client";
import type { KnowledgeDocument, MemoryItem, MemorySearchResponse } from "@/shared/types/api";

export function listMemory(projectId: string): Promise<MemoryItem[]> {
  return getJson<MemoryItem[]>(`/memory?project_id=${encodeURIComponent(projectId)}`);
}

export function searchMemory(projectId: string, query: string): Promise<MemorySearchResponse> {
  return apiRequest<MemorySearchResponse>("/memory/search", { method: "POST", body: { project_id: projectId, query } });
}

export function confirmMemory(memoryId: string): Promise<MemoryItem> {
  return apiRequest<MemoryItem>(`/memory/${memoryId}/confirm`, { method: "POST" });
}

export function pinMemory(memoryId: string): Promise<MemoryItem> {
  return apiRequest<MemoryItem>(`/memory/${memoryId}/pin`, { method: "POST" });
}

export function archiveMemory(memoryId: string): Promise<MemoryItem> {
  return apiRequest<MemoryItem>(`/memory/${memoryId}/archive`, { method: "POST" });
}

export function deleteMemory(memoryId: string): Promise<void> {
  return apiRequest<void>(`/memory/${memoryId}`, { method: "DELETE" });
}

export function listKnowledgeDocuments(projectId: string): Promise<KnowledgeDocument[]> {
  return getJson<KnowledgeDocument[]>(`/knowledge/documents?project_id=${encodeURIComponent(projectId)}`);
}

export function deleteKnowledgeDocument(documentId: string): Promise<void> {
  return apiRequest<void>(`/knowledge/documents/${documentId}`, { method: "DELETE" });
}

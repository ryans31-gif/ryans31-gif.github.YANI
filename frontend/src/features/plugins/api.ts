import { apiRequest, getJson } from "@/shared/api/http-client";
import type { PluginInstallResponse, PluginRecord } from "@/shared/types/api";

export function listPlugins() { return getJson<PluginRecord[]>("/api/v1/plugins"); }
export function validatePlugin(manifest: Record<string, unknown>) { return apiRequest<PluginInstallResponse>("/api/v1/plugin-catalog/validate-package", { method: "POST", body: { manifest, source: "local", approved: false } }); }
export function installPlugin(manifest: Record<string, unknown>, decisions: Record<string, string>) { return apiRequest<PluginInstallResponse>("/api/v1/plugins/install", { method: "POST", body: { manifest, source: "local", approved: true, decisions } }); }
export function setPluginEnabled(pluginId: string, enabled: boolean) { return apiRequest<PluginRecord>(`/api/v1/plugins/${encodeURIComponent(pluginId)}/${enabled ? "enable" : "disable"}`, { method: "POST" }); }
export function uninstallPlugin(pluginId: string) { return apiRequest<void>(`/api/v1/plugins/${encodeURIComponent(pluginId)}/uninstall`, { method: "POST", body: { delete_data: false } }); }
export function rollbackPlugin(pluginId: string) { return apiRequest<PluginRecord>(`/api/v1/plugins/${encodeURIComponent(pluginId)}/rollback`, { method: "POST" }); }
export function updatePlugin(pluginId: string, manifest: Record<string, unknown>, decisions: Record<string, string> = {}) {
  return apiRequest<PluginInstallResponse>(`/api/v1/plugins/${encodeURIComponent(pluginId)}/update`, { method: "POST", body: { manifest, decisions, approved: true, source: "catalog" } });
}
export function pluginHealth(pluginId: string) { return apiRequest<Record<string, unknown>>(`/api/v1/plugins/${encodeURIComponent(pluginId)}/health`); }
export function pluginPermissions(pluginId: string) { return apiRequest<Array<Record<string, unknown>>>(`/api/v1/plugins/${encodeURIComponent(pluginId)}/permissions`); }
export function catalogMetadata() { return getJson<Record<string, unknown>>("/api/v1/plugin-catalog/metadata"); }

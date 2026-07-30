import { apiRequest, getJson } from "@/shared/api/http-client";

export interface OperationEnvironment { id: string; name: string; environment_type: string; provider: string; region: string | null; status: string; }
export interface OperationRelease { id: string; version: string; source_commit: string; status: string; }
export interface DeploymentPlan { id: string; environment_id: string; release_id: string; purpose: string; risk_level: string; approval_status: string; strategy: string; }
export function getOperationEnvironments() { return getJson<OperationEnvironment[]>("/api/v1/operations/environments"); }
export function getOperationReleases() { return getJson<OperationRelease[]>("/api/v1/releases"); }
export function createDeploymentPlan(input: { environment_id: string; release_id: string; purpose: string; rollback_plan: string }) { return apiRequest<DeploymentPlan>("/api/v1/deployments/plans", { method: "POST", body: input }); }
export function approveDeploymentPlan(planId: string) { return apiRequest<DeploymentPlan>(`/api/v1/deployments/plans/${planId}/approve`, { method: "POST", body: { comments: "Approved from Operations Center" } }); }
export function getOperationsHealth() { return getJson<Record<string, unknown>>("/api/v1/operations/health"); }

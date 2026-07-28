import { apiRequest, getJson, streamServerEvents } from "@/shared/api/http-client";
import type {
  ExecutionEvent,
  ExecutionJob,
  ExecutionPlan,
  RunnerCapability,
  RunnerType,
} from "@/shared/types/api";

export interface CommandDraft {
  executable: string;
  arguments: string[];
  working_directory: string;
  expected_output: string;
  expected_changes: string[];
  timeout_seconds: number;
  network: {
    required: boolean;
    reason: string | null;
    allowed_hosts: string[];
    credentials_required: boolean;
  };
  stop_plan_on_failure: boolean;
}

export function createExecutionPlan(input: {
  project_id: string;
  title: string;
  purpose: string;
  commands: CommandDraft[];
  runner_type: RunnerType;
}): Promise<ExecutionPlan> {
  return apiRequest("/execution/plans", { method: "POST", body: input });
}

export function approveExecutionPlan(planId: string): Promise<ExecutionPlan> {
  return apiRequest(`/execution/plans/${planId}/approve`, { method: "POST" });
}

export function rejectExecutionPlan(planId: string): Promise<ExecutionPlan> {
  return apiRequest(`/execution/plans/${planId}/reject`, { method: "POST" });
}

export function queueExecution(planId: string, runnerType: RunnerType): Promise<ExecutionJob> {
  return apiRequest("/execution/jobs", {
    method: "POST",
    body: { plan_id: planId, runner_type: runnerType },
  });
}

export function cancelExecution(jobId: string): Promise<{ cancellation_requested: boolean }> {
  return apiRequest(`/execution/jobs/${jobId}/cancel`, { method: "POST" });
}

export function stopAllExecution(): Promise<{ cancelled_jobs: number }> {
  return apiRequest("/execution/stop-all", { method: "POST" });
}

export function getExecutionHistory(projectId?: string): Promise<ExecutionJob[]> {
  const query = projectId ? `?project_id=${encodeURIComponent(projectId)}` : "";
  return getJson(`/execution/history${query}`);
}

export function getExecutionJob(jobId: string): Promise<ExecutionJob> {
  return getJson(`/execution/jobs/${jobId}`);
}

export function getExecutionCapabilities(): Promise<RunnerCapability[]> {
  return getJson("/execution/capabilities");
}

export function streamExecution(
  jobId: string,
  signal: AbortSignal,
  onEvent: (event: ExecutionEvent) => void,
): Promise<void> {
  return streamServerEvents(`/execution/jobs/${jobId}/stream`, signal, (_name, data) => {
    onEvent(data as unknown as ExecutionEvent);
  });
}

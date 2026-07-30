import type {
  ChatResponse,
  Conversation,
  AgentDefinition,
  AgentTask,
  OrchestrationEvent,
  OrchestrationRun,
  UnifiedAgentResult,
  ExecutionEvent,
  ExecutionJob,
  ExecutionPlan,
  KnowledgeDocument,
  MemoryItem,
  MemorySearchResponse,
  Message,
  ModelInfo,
  NetworkRequirement,
  Project,
  ProjectCreate,
  RunnerCapability,
  RunnerType,
  SessionProfile,
  StreamEvent,
  StopAllResponse,
  TokenResponse,
  PluginRecord,
} from "../core/types";
import { SseParser } from "./sse";

export interface AccessTokenProvider {
  getAccessToken(): Promise<string | undefined>;
  clearSession(): Promise<void>;
}

export interface ApiClientOptions {
  baseUrl: () => string;
  tokenProvider: AccessTokenProvider;
  fetchImplementation?: typeof fetch;
  timeoutMilliseconds?: number;
  retries?: number;
}

export interface AgentConflict {
  id: string;
  orchestration_run_id: string;
  title: string;
  description: string;
  agents_involved: string[];
  task_ids: string[];
  severity: string;
  evidence: string[];
  options: string[];
  recommended_resolution: string;
  user_decision_required: boolean;
  status: string;
  resolution: string | null;
}

export class ApiError extends Error {
  public constructor(
    message: string,
    public readonly status: number,
    public readonly code?: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export class ApiClient {
  private readonly fetchImplementation: typeof fetch;
  private readonly timeoutMilliseconds: number;
  private readonly retries: number;

  public constructor(private readonly options: ApiClientOptions) {
    this.fetchImplementation = options.fetchImplementation ?? fetch;
    this.timeoutMilliseconds = options.timeoutMilliseconds ?? 30_000;
    this.retries = options.retries ?? 2;
  }

  public async signIn(email: string, password: string, signal?: AbortSignal): Promise<TokenResponse> {
    const body = new URLSearchParams({ username: email, password });
    return this.request<TokenResponse>("/auth/token", {
      method: "POST",
      body,
      signal,
      authenticated: false,
      retryable: false,
    });
  }

  public async refresh(refreshToken: string, signal?: AbortSignal): Promise<TokenResponse> {
    return this.request<TokenResponse>("/auth/token/refresh", {
      method: "POST",
      body: JSON.stringify({ refresh_token: refreshToken }),
      signal,
      authenticated: false,
      retryable: false,
    });
  }

  public getSession(signal?: AbortSignal): Promise<SessionProfile> {
    return this.request<SessionProfile>("/auth/session", { signal });
  }

  public listProjects(signal?: AbortSignal): Promise<Project[]> {
    return this.request<Project[]>("/projects", { signal });
  }

  public createProject(project: ProjectCreate, signal?: AbortSignal): Promise<Project> {
    return this.request<Project>("/projects", {
      method: "POST",
      body: JSON.stringify(project),
      signal,
      retryable: false,
    });
  }

  public listConversations(projectId: string, signal?: AbortSignal): Promise<Conversation[]> {
    return this.request<Conversation[]>(`/projects/${encodeURIComponent(projectId)}/conversations`, {
      signal,
    });
  }

  public createConversation(
    projectId: string,
    title: string,
    signal?: AbortSignal,
  ): Promise<Conversation> {
    return this.request<Conversation>("/conversations", {
      method: "POST",
      body: JSON.stringify({ project_id: projectId, title }),
      signal,
      retryable: false,
    });
  }

  public listMessages(conversationId: string, signal?: AbortSignal): Promise<Message[]> {
    return this.request<Message[]>(
      `/conversations/${encodeURIComponent(conversationId)}/messages`,
      { signal },
    );
  }

  public chat(
    content: string,
    conversationId: string,
    signal?: AbortSignal,
  ): Promise<ChatResponse> {
    return this.request<ChatResponse>("/chat", {
      method: "POST",
      body: JSON.stringify({ content, conversation_id: conversationId }),
      signal,
      retryable: false,
      timeoutMilliseconds: 90_000,
    });
  }

  public listModels(signal?: AbortSignal): Promise<ModelInfo[]> {
    return this.request<ModelInfo[]>("/models", { signal });
  }

  public listPlugins(signal?: AbortSignal): Promise<PluginRecord[]> {
    return this.request<PluginRecord[]>("/plugins", { signal });
  }

  public listPluginUpdates(signal?: AbortSignal): Promise<PluginRecord[]> {
    return this.request<PluginRecord[]>("/plugin-updates", { signal });
  }

  public getPluginCatalogMetadata(signal?: AbortSignal): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>("/plugin-catalog/metadata", { signal });
  }

  public setPluginEnabled(pluginId: string, enabled: boolean, signal?: AbortSignal): Promise<PluginRecord> {
    return this.request<PluginRecord>(`/plugins/${encodeURIComponent(pluginId)}/${enabled ? "enable" : "disable"}`, { method: "POST", signal, retryable: false });
  }

  public uninstallPlugin(pluginId: string, signal?: AbortSignal): Promise<void> {
    return this.request<void>(`/plugins/${encodeURIComponent(pluginId)}/uninstall`, { method: "POST", body: JSON.stringify({ delete_data: false }), signal, retryable: false });
  }

  public updatePlugin(pluginId: string, payload: Record<string, unknown>, signal?: AbortSignal): Promise<unknown> {
    return this.request<unknown>(`/plugins/${encodeURIComponent(pluginId)}/update`, { method: "POST", body: JSON.stringify(payload), signal, retryable: false });
  }

  public rollbackPlugin(pluginId: string, signal?: AbortSignal): Promise<PluginRecord> {
    return this.request<PluginRecord>(`/plugins/${encodeURIComponent(pluginId)}/rollback`, { method: "POST", signal, retryable: false });
  }

  public listOperationEnvironments(signal?: AbortSignal): Promise<Array<Record<string, unknown>>> {
    return this.request<Array<Record<string, unknown>>>("/operations/environments", { signal });
  }

  public listReleases(signal?: AbortSignal): Promise<Array<Record<string, unknown>>> {
    return this.request<Array<Record<string, unknown>>>("/releases", { signal });
  }

  public createDeploymentPlan(payload: Record<string, unknown>, signal?: AbortSignal): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>("/deployments/plans", { method: "POST", body: JSON.stringify(payload), signal, retryable: false });
  }

  public approveDeploymentPlan(planId: string, signal?: AbortSignal): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>(`/deployments/plans/${encodeURIComponent(planId)}/approve`, { method: "POST", body: JSON.stringify({ comments: "Approved from VS Code" }), signal, retryable: false });
  }

  public getOperationsHealth(signal?: AbortSignal): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>("/operations/health", { signal });
  }

  public getExecutionCapabilities(signal?: AbortSignal): Promise<RunnerCapability[]> {
    return this.request<RunnerCapability[]>("/execution/capabilities", { signal });
  }

  public createExecutionPlan(
    payload: {
      project_id: string;
      conversation_id?: string | null;
      title: string;
      purpose: string;
      commands: Array<{
        executable: string;
        arguments: string[];
        working_directory: string;
        environment_variable_names: string[];
        expected_output: string;
        expected_changes: string[];
        timeout_seconds: number;
        network: NetworkRequirement;
        execution_order: number;
        stop_plan_on_failure: boolean;
      }>;
      resource_limits: {
        cpu_count: number;
        memory_mb: number;
        process_count: number;
        output_bytes: number;
      };
      runner_type: RunnerType;
    },
    signal?: AbortSignal,
  ): Promise<ExecutionPlan> {
    return this.request<ExecutionPlan>("/execution/plans", {
      method: "POST",
      body: JSON.stringify(payload),
      signal,
      retryable: false,
    });
  }

  public approveExecutionPlan(planId: string, signal?: AbortSignal): Promise<ExecutionPlan> {
    return this.request<ExecutionPlan>(`/execution/plans/${encodeURIComponent(planId)}/approve`, {
      method: "POST",
      signal,
      retryable: false,
    });
  }

  public rejectExecutionPlan(planId: string, signal?: AbortSignal): Promise<ExecutionPlan> {
    return this.request<ExecutionPlan>(`/execution/plans/${encodeURIComponent(planId)}/reject`, {
      method: "POST",
      signal,
      retryable: false,
    });
  }

  public queueExecution(planId: string, runnerType?: RunnerType, signal?: AbortSignal): Promise<ExecutionJob> {
    return this.request<ExecutionJob>("/execution/jobs", {
      method: "POST",
      body: JSON.stringify({ plan_id: planId, runner_type: runnerType }),
      signal,
      retryable: false,
    });
  }

  public getExecutionJob(jobId: string, signal?: AbortSignal): Promise<ExecutionJob> {
    return this.request<ExecutionJob>(`/execution/jobs/${encodeURIComponent(jobId)}`, {
      signal,
    });
  }

  public cancelExecution(jobId: string, signal?: AbortSignal): Promise<StopAllResponse> {
    return this.request<StopAllResponse>(`/execution/jobs/${encodeURIComponent(jobId)}/cancel`, {
      method: "POST",
      signal,
      retryable: false,
    });
  }

  public stopAllOperations(signal?: AbortSignal): Promise<StopAllResponse> {
    return this.request<StopAllResponse>("/execution/stop-all", {
      method: "POST",
      signal,
      retryable: false,
    });
  }

  public getExecutionHistory(projectId?: string, limit = 50, signal?: AbortSignal): Promise<ExecutionJob[]> {
    const query = new URLSearchParams();
    if (projectId !== undefined) {
      query.set("project_id", projectId);
    }
    query.set("limit", String(limit));
    return this.request<ExecutionJob[]>(`/execution/history?${query.toString()}`, { signal });
  }

  public listAgents(signal?: AbortSignal): Promise<AgentDefinition[]> {
    return this.request<AgentDefinition[]>("/agents", { signal });
  }

  public updateAgent(
    agentId: string,
    values: { enabled?: boolean; model_name?: string },
    signal?: AbortSignal,
  ): Promise<AgentDefinition> {
    return this.request<AgentDefinition>(`/agents/${encodeURIComponent(agentId)}`, {
      method: "PATCH",
      body: JSON.stringify(values),
      signal,
      retryable: false,
    });
  }

  public listOrchestrations(projectId?: string, signal?: AbortSignal): Promise<OrchestrationRun[]> {
    const query = projectId === undefined ? "" : `?project_id=${encodeURIComponent(projectId)}`;
    return this.request<OrchestrationRun[]>(`/orchestrations${query}`, { signal });
  }

  public createOrchestration(payload: {
    project_id: string;
    conversation_id?: string | null;
    title: string;
    objective: string;
    mode?: string;
    maximum_concurrent_agents?: number;
  }, signal?: AbortSignal): Promise<OrchestrationRun> {
    return this.request<OrchestrationRun>("/orchestrations", {
      method: "POST",
      body: JSON.stringify(payload),
      signal,
      retryable: false,
    });
  }

  public getOrchestration(runId: string, signal?: AbortSignal): Promise<OrchestrationRun> {
    return this.request<OrchestrationRun>(`/orchestrations/${encodeURIComponent(runId)}`, { signal });
  }

  public approveOrchestration(runId: string, signal?: AbortSignal): Promise<OrchestrationRun> {
    return this.request<OrchestrationRun>(`/orchestrations/${encodeURIComponent(runId)}/approve`, {
      method: "POST", signal, retryable: false,
    });
  }

  public startOrchestration(runId: string, signal?: AbortSignal): Promise<OrchestrationRun> {
    return this.request<OrchestrationRun>(`/orchestrations/${encodeURIComponent(runId)}/start`, {
      method: "POST", signal, retryable: false,
    });
  }

  public pauseOrchestration(runId: string, signal?: AbortSignal): Promise<OrchestrationRun> {
    return this.request<OrchestrationRun>(`/orchestrations/${encodeURIComponent(runId)}/pause`, {
      method: "POST", signal, retryable: false,
    });
  }

  public resumeOrchestration(runId: string, signal?: AbortSignal): Promise<OrchestrationRun> {
    return this.request<OrchestrationRun>(`/orchestrations/${encodeURIComponent(runId)}/resume`, {
      method: "POST", signal, retryable: false,
    });
  }

  public cancelOrchestration(runId: string, signal?: AbortSignal): Promise<OrchestrationRun> {
    return this.request<OrchestrationRun>(`/orchestrations/${encodeURIComponent(runId)}/cancel`, {
      method: "POST", signal, retryable: false,
    });
  }

  public requestOrchestrationChanges(runId: string, feedback: string, signal?: AbortSignal): Promise<OrchestrationRun> {
    return this.request<OrchestrationRun>(`/orchestrations/${encodeURIComponent(runId)}/request-changes`, {
      method: "POST", body: JSON.stringify({ feedback }), signal, retryable: false,
    });
  }

  public listAgentTasks(runId: string, signal?: AbortSignal): Promise<AgentTask[]> {
    return this.request<AgentTask[]>(`/orchestrations/${encodeURIComponent(runId)}/tasks`, { signal });
  }

  public retryAgentTask(taskId: string, signal?: AbortSignal): Promise<AgentTask> {
    return this.request<AgentTask>(`/agent-tasks/${encodeURIComponent(taskId)}/retry`, {
      method: "POST", signal, retryable: false,
    });
  }

  public reassignAgentTask(taskId: string, agentId: string, signal?: AbortSignal): Promise<AgentTask> {
    return this.request<AgentTask>(`/agent-tasks/${encodeURIComponent(taskId)}/reassign`, {
      method: "POST", body: JSON.stringify({ agent_id: agentId }), signal, retryable: false,
    });
  }

  public listOrchestrationEvents(runId: string, signal?: AbortSignal): Promise<OrchestrationEvent[]> {
    return this.request<OrchestrationEvent[]>(`/orchestrations/${encodeURIComponent(runId)}/events`, { signal });
  }

  public getUnifiedAgentResult(runId: string, signal?: AbortSignal): Promise<UnifiedAgentResult | null> {
    return this.request<UnifiedAgentResult | null>(`/orchestrations/${encodeURIComponent(runId)}/results`, { signal });
  }

  public async streamOrchestration(
    runId: string,
    signal: AbortSignal,
    onEvent: (event: OrchestrationEvent & { event_type: string }) => Promise<void> | void,
  ): Promise<void> {
    const response = await this.fetchResponse(`/orchestrations/${encodeURIComponent(runId)}/stream`, {
      signal,
      timeoutMilliseconds: 0,
    });
    if (response.body === null) throw new ApiError("The backend returned an empty orchestration stream", response.status);
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    try {
      for (;;) {
        const result = await reader.read();
        if (result.done) break;
        buffer += decoder.decode(result.value, { stream: true }).replaceAll("\r\n", "\n");
        const parts = buffer.split("\n\n");
        buffer = parts.pop() ?? "";
        for (const part of parts) {
          const event = parseOrchestrationSseEvent(part);
          if (event !== undefined) await onEvent(event);
        }
      }
      if (buffer.trim()) {
        const event = parseOrchestrationSseEvent(buffer);
        if (event !== undefined) await onEvent(event);
      }
    } finally {
      reader.releaseLock();
    }
  }

  public listAgentConflicts(runId: string, signal?: AbortSignal): Promise<AgentConflict[]> {
    return this.request<AgentConflict[]>(`/conflicts?run_id=${encodeURIComponent(runId)}`, { signal });
  }

  public resolveAgentConflict(conflictId: string, resolution: string, signal?: AbortSignal): Promise<AgentConflict> {
    return this.request<AgentConflict>(`/conflicts/${encodeURIComponent(conflictId)}/resolve`, {
      method: "POST", body: JSON.stringify({ resolution }), signal, retryable: false,
    });
  }

  public listMemory(projectId: string, signal?: AbortSignal): Promise<MemoryItem[]> {
    return this.request<MemoryItem[]>(`/memory?project_id=${encodeURIComponent(projectId)}`, { signal });
  }

  public searchMemory(projectId: string, query: string, signal?: AbortSignal): Promise<MemorySearchResponse> {
    return this.request<MemorySearchResponse>("/memory/search", { method: "POST", body: JSON.stringify({ project_id: projectId, query }), signal, retryable: false });
  }

  public createMemory(payload: { project_id: string; title: string; content: string; memory_type?: string; explicit_remember?: boolean }, signal?: AbortSignal): Promise<MemoryItem> {
    return this.request<MemoryItem>("/memory", { method: "POST", body: JSON.stringify(payload), signal, retryable: false });
  }

  public confirmMemory(memoryId: string, signal?: AbortSignal): Promise<MemoryItem> {
    return this.request<MemoryItem>(`/memory/${encodeURIComponent(memoryId)}/confirm`, { method: "POST", signal, retryable: false });
  }

  public pinMemory(memoryId: string, signal?: AbortSignal): Promise<MemoryItem> {
    return this.request<MemoryItem>(`/memory/${encodeURIComponent(memoryId)}/pin`, { method: "POST", signal, retryable: false });
  }

  public deleteMemory(memoryId: string, signal?: AbortSignal): Promise<void> {
    return this.request<void>(`/memory/${encodeURIComponent(memoryId)}`, { method: "DELETE", signal, retryable: false });
  }

  public listKnowledgeDocuments(projectId: string, signal?: AbortSignal): Promise<KnowledgeDocument[]> {
    return this.request<KnowledgeDocument[]>(`/knowledge/documents?project_id=${encodeURIComponent(projectId)}`, { signal });
  }

  public deleteKnowledgeDocument(documentId: string, signal?: AbortSignal): Promise<void> {
    return this.request<void>(`/knowledge/documents/${encodeURIComponent(documentId)}`, { method: "DELETE", signal, retryable: false });
  }

  public ingestKnowledgeDocument(payload: { project_id: string; relative_path: string; filename?: string; media_type: string; content: string }, signal?: AbortSignal): Promise<KnowledgeDocument> {
    return this.request<KnowledgeDocument>("/knowledge/documents", { method: "POST", body: JSON.stringify(payload), signal, retryable: false });
  }

  public updateMemoryPolicy(projectId: string, values: Record<string, boolean>, signal?: AbortSignal): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>("/memory/policies", { method: "PATCH", body: JSON.stringify({ project_id: projectId, ...values }), signal, retryable: false });
  }

  public async streamExecution(
    jobId: string,
    signal: AbortSignal,
    onEvent: (event: ExecutionEvent) => Promise<void> | void,
  ): Promise<void> {
    const response = await this.fetchResponse(`/execution/jobs/${encodeURIComponent(jobId)}/stream`, {
      signal,
      timeoutMilliseconds: 0,
    });
    if (response.body === null) {
      throw new ApiError("The backend returned an empty execution stream", response.status);
    }
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    try {
      for (;;) {
        const result = await reader.read();
        if (result.done) {
          break;
        }
        buffer += decoder.decode(result.value, { stream: true }).replaceAll("\r\n", "\n");
        const parts = buffer.split("\n\n");
        buffer = parts.pop() ?? "";
        for (const part of parts) {
          const event = parseSseEvent(part);
          if (event !== undefined) {
            await onEvent(event);
          }
        }
      }
      if (buffer.trim()) {
        const event = parseSseEvent(buffer);
        if (event !== undefined) {
          await onEvent(event);
        }
      }
    } finally {
      reader.releaseLock();
    }
  }

  public async *streamChat(
    content: string,
    conversationId: string,
    signal?: AbortSignal,
  ): AsyncGenerator<StreamEvent> {
    const response = await this.fetchResponse("/chat/stream", {
      method: "POST",
      body: JSON.stringify({ content, conversation_id: conversationId }),
      signal,
      retryable: false,
      timeoutMilliseconds: 90_000,
    });
    if (response.body === null) {
      throw new ApiError("The backend returned an empty response stream", response.status);
    }
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    const parser = new SseParser();
    try {
      for (;;) {
        const result = await reader.read();
        if (result.done) {
          break;
        }
        for (const event of parser.push(decoder.decode(result.value, { stream: true }))) {
          yield event;
        }
      }
      for (const event of parser.finish()) {
        yield event;
      }
    } finally {
      reader.releaseLock();
    }
  }

  private async request<T>(path: string, request: RequestOptions = {}): Promise<T> {
    const response = await this.fetchResponse(path, request);
    if (response.status === 204) {
      return undefined as T;
    }
    return (await response.json()) as T;
  }

  private async fetchResponse(path: string, request: RequestOptions): Promise<Response> {
    const method = request.method ?? "GET";
    const retryable = request.retryable ?? method === "GET";
    const attempts = retryable ? this.retries + 1 : 1;
    let finalError: unknown;
    for (let attempt = 0; attempt < attempts; attempt += 1) {
      try {
        const response = await this.fetchOnce(path, request);
        if (!response.ok) {
          const error = await ApiClient.toApiError(response);
          if (response.status === 401 && request.authenticated !== false) {
            await this.options.tokenProvider.clearSession();
          }
          if (!retryable || ![429, 502, 503, 504].includes(response.status) || attempt + 1 >= attempts) {
            throw error;
          }
          finalError = error;
          continue;
        }
        return response;
      } catch (error) {
        if (error instanceof ApiError || isAbortError(error) || !retryable || attempt + 1 >= attempts) {
          throw error;
        }
        finalError = error;
      }
    }
    throw finalError instanceof Error ? finalError : new Error("API request failed");
  }

  private async fetchOnce(path: string, request: RequestOptions): Promise<Response> {
    const timeout = AbortSignal.timeout(request.timeoutMilliseconds ?? this.timeoutMilliseconds);
    const signal = request.signal === undefined ? timeout : AbortSignal.any([request.signal, timeout]);
    const headers = new Headers(request.headers);
    if (request.body !== undefined && !(request.body instanceof URLSearchParams)) {
      headers.set("Content-Type", "application/json");
    }
    if (request.authenticated !== false) {
      const token = await this.options.tokenProvider.getAccessToken();
      if (token !== undefined) {
        headers.set("Authorization", `Bearer ${token}`);
      }
    }
    const baseUrl = this.options.baseUrl().replace(/\/$/u, "");
    return this.fetchImplementation(`${baseUrl}${path}`, {
      method: request.method ?? "GET",
      headers,
      body: request.body,
      signal,
    });
  }

  private static async toApiError(response: Response): Promise<ApiError> {
    let detail = response.statusText || "Backend request failed";
    let code: string | undefined;
    try {
      const body = (await response.json()) as { detail?: unknown; code?: unknown };
      if (typeof body.detail === "string") {
        detail = body.detail;
      }
      if (typeof body.code === "string") {
        code = body.code;
      }
    } catch {
      // A non-JSON error body is represented by the HTTP status text.
    }
    return new ApiError(detail, response.status, code);
  }
}

interface RequestOptions {
  method?: string;
  headers?: HeadersInit;
  body?: BodyInit;
  signal?: AbortSignal;
  authenticated?: boolean;
  retryable?: boolean;
  timeoutMilliseconds?: number;
}

function parseSseEvent(block: string): ExecutionEvent | undefined {
  const lines = block.split("\n").map((line) => line.trimEnd());
  let eventName = "";
  let data = "";
  for (const line of lines) {
    if (line.startsWith("event:")) {
      eventName = line.slice(6).trim();
    } else if (line.startsWith("data:")) {
      data += line.slice(5).trimStart();
    }
  }
  if (!eventName || !data) {
    return undefined;
  }
  try {
    const parsed = JSON.parse(data) as unknown;
    if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) {
      return undefined;
    }
    return parsed as ExecutionEvent;
  } catch {
    return undefined;
  }
}

function parseOrchestrationSseEvent(block: string): OrchestrationEvent | undefined {
  const lines = block.split("\n").map((line) => line.trimEnd());
  let data = "";
  for (const line of lines) {
    if (line.startsWith("data:")) data += line.slice(5).trimStart();
  }
  if (!data) return undefined;
  try {
    const parsed = JSON.parse(data) as unknown;
    if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) return undefined;
    const event = parsed as Partial<OrchestrationEvent>;
    return typeof event.sequence === "number" && typeof event.event_type === "string" && event.data !== undefined
      ? event as OrchestrationEvent
      : undefined;
  } catch {
    return undefined;
  }
}

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && ["AbortError", "TimeoutError"].includes(error.name);
}


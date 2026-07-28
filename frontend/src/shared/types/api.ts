export type MessageRole = "system" | "user" | "assistant" | "tool";
export type MessageStatus = "pending" | "completed" | "failed" | "cancelled";

export interface Session {
  subject: string;
  roles: string[];
  permissions: string[];
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string | null;
  token_type: "bearer";
  expires_in: number;
}

export interface Project {
  id: string;
  owner_id: string;
  name: string;
  description: string | null;
  problem_statement: string | null;
  intended_users: string | null;
  requirements: string | null;
  decisions: string | null;
  risks: string | null;
  technology_stack: string[];
  stage: string;
  status: string;
  learning_mode: boolean;
  conversation_count: number;
  recent_conversation_id: string | null;
  recent_conversation_title: string | null;
  recommended_next_action: string;
  created_at: string;
  updated_at: string;
}

export interface ProjectInput {
  name: string;
  description?: string;
  problem_statement?: string;
  intended_users?: string;
  requirements?: string;
  technology_stack: string[];
  stage: string;
  learning_mode: boolean;
}

export interface Conversation {
  id: string;
  project_id: string;
  created_by_id: string | null;
  title: string;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface Message {
  id: string;
  conversation_id: string;
  role: MessageRole;
  content: string;
  status: MessageStatus;
  model_name: string | null;
  provider_name: string | null;
  input_token_count: number | null;
  output_token_count: number | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface ChatResponse {
  conversation_id: string;
  message_id: string;
  content: string;
  provider: string;
  model: string;
  intent: string;
  status: MessageStatus;
  created_at: string;
  input_token_count: number | null;
  output_token_count: number | null;
}

export interface ModelInfo {
  provider: string;
  model: string;
  enabled: boolean;
  supports_streaming: boolean;
  context_window?: number | null;
}

export interface ProblemDetail {
  detail?: string;
  code?: string;
  status?: number;
}

export type OrchestrationMode = "advisory" | "proposal" | "approved_build" | "review" | "learning";
export type OrchestrationStatus = "planned" | "waiting_for_approval" | "running" | "paused" | "waiting_for_user" | "completed" | "failed" | "cancelled";
export type TaskStatus = "planned" | "ready" | "in_progress" | "blocked" | "waiting_for_review" | "waiting_for_user" | "completed" | "failed" | "cancelled" | "superseded";

export interface AgentDefinition {
  id: string;
  name: string;
  role: string;
  description: string;
  capabilities: string[];
  supported_task_types: string[];
  model_name: string;
  enabled: boolean;
  system_prompt_version: string;
  maximum_context_tokens: number;
  default_timeout_seconds: number;
  review_responsibilities: string[];
}

export interface OrchestrationRun {
  id: string;
  user_id: string;
  project_id: string;
  conversation_id: string | null;
  title: string;
  objective: string;
  mode: OrchestrationMode;
  status: OrchestrationStatus;
  lead_agent_id: string | null;
  maximum_concurrent_agents: number;
  created_at: string;
  updated_at: string;
  started_at: string | null;
  completed_at: string | null;
  cancelled_at: string | null;
  failure_reason: string | null;
}

export interface AgentTask {
  id: string;
  orchestration_run_id: string;
  parent_task_id: string | null;
  title: string;
  description: string;
  required_capabilities: string[];
  assigned_agent_id: string | null;
  expected_output: string;
  dependencies: string[];
  priority: number;
  risk_level: string;
  status: TaskStatus;
  retry_count: number;
  maximum_retries: number;
  timeout_seconds: number;
  started_at: string | null;
  completed_at: string | null;
}

export interface OrchestrationEvent {
  sequence: number;
  event_type: string;
  data: Record<string, unknown>;
  created_at: string;
}

export interface UnifiedAgentResult {
  summary: string;
  findings: string[];
  recommendations: string[];
  affected_files: string[];
  required_tests: string[];
  proposed_changes: Array<Record<string, unknown>>;
  proposal_ready: boolean;
}

export interface PluginRecord {
  id: string;
  plugin_id: string;
  name: string;
  version: string;
  publisher: string;
  status: string;
  enabled: boolean;
  trust_level: string;
  signature_status: string;
  capabilities: string[];
  permissions: Array<Record<string, unknown>>;
  last_health_check_at?: string | null;
  failure_count: number;
  crash_count: number;
  quarantined_at?: string | null;
}

export interface PluginInstallResponse {
  preview: boolean;
  plugin_id: string;
  manifest: Record<string, unknown>;
  trust_level: string;
  signature_status: string;
  compatibility: { compatible: boolean; reasons: string[] };
  permission_review: { requested: Array<Record<string, unknown>>; forbidden: string[]; decisions: Record<string, string> };
  status: string;
  message: string;
}

export interface StreamEvent {
  event: "start" | "token" | "complete" | "error";
  data: Record<string, unknown>;
}

export type ExecutionRisk = "low" | "medium" | "high" | "critical";
export type ExecutionStatus =
  | "proposed"
  | "approval_required"
  | "approved"
  | "rejected"
  | "queued"
  | "running"
  | "completed"
  | "failed"
  | "cancelled"
  | "timed_out";
export type RunnerType = "docker" | "local" | "mock";

export interface ExecutionNetworkRequirement {
  required: boolean;
  reason: string | null;
  allowed_hosts: string[];
  credentials_required: boolean;
}

export interface ExecutionCommand {
  id: string;
  executable: string;
  arguments: string[];
  working_directory: string;
  environment_variable_names: string[];
  expected_output: string;
  expected_changes: string[];
  timeout_seconds: number;
  network: ExecutionNetworkRequirement;
  risk_level: ExecutionRisk;
  category: string;
  execution_order: number;
  stop_plan_on_failure: boolean;
  approval_status: string;
  execution_status: ExecutionStatus;
  exit_code: number | null;
  duration_ms: number | null;
}

export interface ExecutionPlan {
  id: string;
  project_id: string;
  conversation_id: string | null;
  title: string;
  purpose: string;
  commands: ExecutionCommand[];
  risk_level: ExecutionRisk;
  expected_changes: string[];
  network: ExecutionNetworkRequirement;
  environment_requirements: string[];
  timeout_seconds: number;
  resource_limits: {
    cpu_count: number;
    memory_mb: number;
    process_count: number;
    output_bytes: number;
  };
  approval_status: string;
  status: ExecutionStatus;
  created_at: string;
  expires_at: string;
  updated_at: string | null;
}

export interface ExecutionJob {
  id: string;
  plan_id: string;
  runner_type: RunnerType;
  status: ExecutionStatus;
  queued_at: string;
  started_at: string | null;
  completed_at: string | null;
  cancelled_at: string | null;
  exit_code: number | null;
  failure_reason: string | null;
  output_truncated: boolean;
  created_at: string;
  updated_at: string | null;
}

export interface ExecutionEvent {
  job_id: string;
  sequence_number: number;
  event: string;
  stream: "system" | "stdout" | "stderr";
  content: string;
  created_at: string;
}

export interface RunnerCapability {
  available: boolean;
  runner_type: RunnerType;
  detail: string;
  reduced_isolation: boolean;
}

export type MemoryScope = "session" | "conversation" | "project" | "user_preference" | "organization";
export type MemoryStatus = "active" | "unconfirmed" | "stale" | "superseded" | "archived" | "deleted";
export type MemoryType = string;

export interface MemoryItem {
  id: string;
  user_id: string;
  project_id: string | null;
  conversation_id: string | null;
  scope: MemoryScope;
  category: string;
  memory_type: MemoryType;
  title: string;
  content: string;
  source_type: string;
  confidence: number;
  importance: number;
  status: MemoryStatus;
  is_pinned: boolean;
  requires_confirmation: boolean;
  confirmed_at: string | null;
  last_verified_at: string | null;
  expires_at: string | null;
  superseded_by_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface MemoryCitation {
  kind: string;
  source_id: string;
  title: string;
  relative_path?: string | null;
  heading_path?: string | null;
  page_number?: number | null;
  start_line?: number | null;
  end_line?: number | null;
  chunk_id?: string | null;
  checksum?: string | null;
  status?: string | null;
}

export interface MemorySearchResponse {
  memories: MemoryItem[];
  chunks: Array<Record<string, unknown>>;
  citations: MemoryCitation[];
  candidate_count: number;
  selected_count: number;
  duration_ms: number;
}

export interface KnowledgeDocument {
  id: string;
  user_id: string;
  project_id: string;
  filename: string;
  relative_path: string;
  media_type: string;
  checksum: string;
  size_bytes: number;
  status: "pending" | "indexing" | "indexed" | "stale" | "failed" | "deleted";
  parser_name: string | null;
  parser_version: string | null;
  chunk_count: number;
  indexed_at: string | null;
  failure_reason: string | null;
  created_at: string;
  updated_at: string;
}

export type ProposalStatus =
  | "proposed"
  | "approved"
  | "modified"
  | "rejected"
  | "superseded";

export interface Proposal {
  id: string;
  title: string;
  recommendation: string;
  rationale: string;
  assumptions: string[];
  alternatives: string[];
  tradeoffs: string[];
  risks: string[];
  requiredDecision: string;
  status: ProposalStatus;
}

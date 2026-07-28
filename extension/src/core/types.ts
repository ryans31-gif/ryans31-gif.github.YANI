export type ContextMode = "selection" | "currentFile" | "relevant" | "custom";

export type PermissionBehavior = "allow" | "ask" | "deny";

export type PermissionName =
  | "readSelection"
  | "readActiveFile"
  | "readWorkspace"
  | "sendCode"
  | "createProposals"
  | "writeWorkspace"
  | "createFiles"
  | "renameFiles"
  | "deleteFiles";

export interface StoredSession {
  accessToken: string;
  refreshToken?: string;
  expiresAt: number;
}

export interface SessionProfile {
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
  name: string;
  description: string | null;
  requirements: string | null;
  decisions: string | null;
  technology_stack: string[];
  status: string;
}

export interface NetworkRequirement {
  required: boolean;
  reason: string | null;
  allowed_hosts: string[];
  credentials_required: boolean;
}

export type RunnerType = "docker" | "local" | "mock";

export interface RunnerCapability {
  available: boolean;
  runner_type: RunnerType;
  detail: string;
  reduced_isolation: boolean;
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
  network: NetworkRequirement;
  risk_level: string;
  category: string;
  execution_order: number;
  stop_plan_on_failure: boolean;
  approval_status: string;
  execution_status: string;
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
  risk_level: string;
  expected_changes: string[];
  network: NetworkRequirement;
  environment_requirements: string[];
  timeout_seconds: number;
  resource_limits: {
    cpu_count: number;
    memory_mb: number;
    process_count: number;
    output_bytes: number;
  };
  approval_status: string;
  status: string;
  created_at: string;
  expires_at: string;
  updated_at: string | null;
}

export interface ExecutionJob {
  id: string;
  plan_id: string;
  runner_type: RunnerType;
  status: string;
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

export interface MemoryItem {
  id: string;
  project_id: string | null;
  scope: string;
  memory_type: string;
  title: string;
  content: string;
  source_type: string;
  status: string;
  is_pinned: boolean;
  requires_confirmation: boolean;
  confidence: number;
  updated_at: string;
}

export interface KnowledgeDocument {
  id: string;
  project_id: string;
  filename: string;
  relative_path: string;
  status: string;
  parser_name: string | null;
  chunk_count: number;
  indexed_at: string | null;
}

export interface MemoryCitation {
  kind: string;
  source_id: string;
  title: string;
  relative_path?: string | null;
  start_line?: number | null;
  end_line?: number | null;
  status?: string | null;
}

export interface MemorySearchResponse {
  memories: MemoryItem[];
  chunks: Array<Record<string, unknown>>;
  citations: MemoryCitation[];
  candidate_count: number;
  selected_count: number;
}

export interface StopAllResponse {
  cancelled_jobs: number;
}

export type AgentRole =
  | "lead_orchestrator"
  | "software_architect"
  | "backend_engineer"
  | "frontend_engineer"
  | "database_specialist"
  | "test_engineer"
  | "devops_specialist"
  | "networking_specialist"
  | "ai_engineer"
  | "security_reviewer"
  | "documentation_specialist";

export type OrchestrationMode = "advisory" | "proposal" | "approved_build" | "review" | "learning";
export type OrchestrationStatus =
  | "planned"
  | "waiting_for_approval"
  | "running"
  | "paused"
  | "waiting_for_user"
  | "completed"
  | "failed"
  | "cancelled";
export type AgentTaskStatus =
  | "planned"
  | "ready"
  | "in_progress"
  | "blocked"
  | "waiting_for_review"
  | "waiting_for_user"
  | "completed"
  | "failed"
  | "cancelled"
  | "superseded";

export interface AgentDefinition {
  id: string;
  name: string;
  role: AgentRole;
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
  status: AgentTaskStatus;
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

export interface ProjectCreate {
  name: string;
  description?: string;
  technology_stack: string[];
  stage: string;
  learning_mode: boolean;
}

export interface Conversation {
  id: string;
  project_id: string;
  title: string;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface Message {
  id: string;
  conversation_id: string;
  role: "system" | "user" | "assistant" | "tool";
  content: string;
  status: "pending" | "completed" | "failed" | "cancelled";
  model_name: string | null;
  provider_name: string | null;
  created_at: string;
}

export interface ChatResponse {
  conversation_id: string;
  message_id: string;
  content: string;
  provider: string;
  model: string;
  intent: string;
  status: string;
  created_at: string;
  input_token_count: number | null;
  output_token_count: number | null;
}

export interface ModelInfo {
  provider: string;
  model: string;
  enabled: boolean;
  supports_streaming: boolean;
}

export interface StreamEvent {
  event: "start" | "token" | "complete" | "error";
  data: Readonly<Record<string, unknown>>;
}

export interface ContextItem {
  relativePath: string;
  language: string;
  content: string;
  diagnostics: string[];
  redactionCount: number;
  selectedContent?: string;
  selection?: TextRange;
}

export interface ContextSummary {
  mode: ContextMode;
  includedFiles: string[];
  excludedFiles: string[];
  approximateCharacters: number;
  detectedSensitiveItems: string[];
}

export interface ContextBundle {
  summary: ContextSummary;
  items: ContextItem[];
}

export type FileOperationKind = "create" | "update" | "rename" | "delete";

export interface CreateOperation {
  kind: "create";
  path: string;
  content: string;
  reason: string;
}

export interface UpdateOperation {
  kind: "update";
  path: string;
  expectedContent: string;
  content: string;
  reason: string;
  range?: TextRange;
}

export interface TextPosition {
  line: number;
  character: number;
}

export interface TextRange {
  start: TextPosition;
  end: TextPosition;
}

export interface RenameOperation {
  kind: "rename";
  path: string;
  newPath: string;
  expectedContent: string;
  reason: string;
}

export interface DeleteOperation {
  kind: "delete";
  path: string;
  expectedContent: string;
  reason: string;
}

export type FileOperation =
  | CreateOperation
  | UpdateOperation
  | RenameOperation
  | DeleteOperation;

export type ProposalStatus =
  | "proposed"
  | "approved"
  | "modified"
  | "rejected"
  | "applied"
  | "failed";

export interface ChangeProposal {
  proposal_id: string;
  title: string;
  summary: string;
  rationale: string;
  assumptions: string[];
  risks: string[];
  files: string[];
  operations: FileOperation[];
  expected_result: string;
  testing_recommendations: string[];
  status: ProposalStatus;
}

export interface FileSnapshot {
  path: string;
  existed: boolean;
  content?: string;
}

export interface ChangeRecord {
  id: string;
  proposalId: string;
  title: string;
  appliedAt: string;
  snapshots: FileSnapshot[];
  appliedSnapshots: FileSnapshot[];
}

export interface RuntimeCapabilities {
  trusted: boolean;
  remote: boolean;
  virtual: boolean;
  web: boolean;
  canModifyWorkspace: boolean;
  notice?: string;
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
  failure_count: number;
  crash_count: number;
}

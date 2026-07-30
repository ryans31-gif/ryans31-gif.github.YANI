import * as vscode from "vscode";

import type { AuthenticationState, SessionManager } from "../auth/sessionManager";
import type { ChatSession } from "../application/chatSession";
import type {
  AgentDefinition,
  AgentTask,
  ContextMode,
  ExecutionJob,
  ExecutionPlan,
  OrchestrationRun,
  PluginRecord,
  PermissionName,
  RuntimeCapabilities,
} from "../core/types";
import type { ApiClient } from "../api/client";
import type { VscodeContextService } from "../context/vscodeContext";
import type { SafeLogger } from "../logging/logger";
import type { OperationController } from "../operations/operationController";
import type { PermissionManager } from "../permissions/permissionManager";
import type { ProjectManager } from "../projects/projectManager";
import type { ProposalApplier } from "../proposals/applier";
import type { ChangeHistory } from "../proposals/history";
import type { ProposalStore } from "../proposals/proposalStore";
import type { VscodeProposalPreview } from "../proposals/vscodePreview";
import { validateProposal } from "../proposals/validator";
import { parseChangeProposal } from "../proposals/parser";
import type { ProposalWorkspaceReader } from "../proposals/validator";
import type { ChatViewProvider } from "../ui/chatView";
import type { YaniStatusBar } from "../ui/statusBar";
import type { TreeNodeDefinition, YaniTreeProvider } from "../ui/treeViews";

export const YANI_COMMANDS = [
  "yani.openChat",
  "yani.newConversation",
  "yani.askAboutSelection",
  "yani.explainSelection",
  "yani.explainCurrentFile",
  "yani.findPossibleBug",
  "yani.suggestImprovements",
  "yani.suggestRefactor",
  "yani.addDocumentation",
  "yani.generateTests",
  "yani.askCustomSelection",
  "yani.explainDiagnostic",
  "yani.addFileToContext",
  "yani.removeFileFromContext",
  "yani.reviewProposedChanges",
  "yani.applyApprovedChanges",
  "yani.rejectProposedChanges",
  "yani.revertLastChange",
  "yani.restoreChangeFile",
  "yani.openPermissions",
  "yani.stopAllOperations",
  "yani.runTests",
  "yani.runLint",
  "yani.runTypeCheck",
  "yani.runBuild",
  "yani.previewExecutionPlan",
  "yani.approveExecutionPlan",
  "yani.rejectExecutionPlan",
  "yani.cancelExecution",
  "yani.openExecutionHistory",
  "yani.searchProjectMemory",
  "yani.rememberDecision",
  "yani.forgetMemory",
  "yani.openMemoryCenter",
  "yani.indexCurrentFile",
  "yani.indexSelectedDocumentation",
  "yani.showSourcesUsed",
  "yani.reindexProjectKnowledge",
  "yani.disableProjectMemory",
  "yani.signIn",
  "yani.signOut",
  "yani.selectProject",
  "yani.createProject",
  "yani.viewChangeHistory",
  "yani.clearChangeHistory",
  "yani.showStatus",
  "yani.startAgentTeam",
  "yani.reviewAgentPlan",
  "yani.pauseOrchestration",
  "yani.resumeOrchestration",
  "yani.cancelOrchestration",
  "yani.retryAgentTask",
  "yani.reassignAgentTask",
  "yani.resolveAgentConflict",
  "yani.openUnifiedProposal",
  "yani.showAgentActivity",
  "yani.openPluginCenter",
  "yani.validatePlugin",
  "yani.enablePlugin",
  "yani.disablePlugin",
  "yani.reviewPluginPermissions",
  "yani.updatePlugin",
  "yani.rollbackPlugin",
  "yani.uninstallPlugin",
  "yani.createPluginProject",
  "yani.openOperationsCenter",
  "yani.createStagingDeploymentPlan",
  "yani.reviewDeploymentPlan",
  "yani.deployStaging",
  "yani.viewDeploymentLogs",
  "yani.runProductionReadinessCheck",
  "yani.viewServiceHealth",
  "yani.rollbackDeployment",
] as const;

interface TreeProviders {
  project: YaniTreeProvider;
  conversations: YaniTreeProvider;
  proposals: YaniTreeProvider;
  permissions: YaniTreeProvider;
  execution?: YaniTreeProvider;
  memory?: YaniTreeProvider;
  knowledge?: YaniTreeProvider;
  agents?: YaniTreeProvider;
  agentTasks?: YaniTreeProvider;
  agentReviews?: YaniTreeProvider;
  agentConflicts?: YaniTreeProvider;
  agentActivity?: YaniTreeProvider;
  unifiedProposal?: YaniTreeProvider;
  plugins?: YaniTreeProvider;
}

export interface CommandControllerDependencies {
  auth: SessionManager;
  api: ApiClient;
  projects: ProjectManager;
  chat: ChatSession;
  view: ChatViewProvider;
  context: VscodeContextService;
  permissions: PermissionManager;
  proposals: ProposalStore;
  preview: VscodeProposalPreview;
  proposalWorkspace: ProposalWorkspaceReader;
  applier: ProposalApplier;
  history: ChangeHistory;
  operations: OperationController;
  statusBar: YaniStatusBar;
  logger: SafeLogger;
  capabilities: () => RuntimeCapabilities;
  clearTemporaryState: () => void;
}

export class CommandController {
  private trees: TreeProviders | undefined;
  private lastExecutionPlan: ExecutionPlan | null = null;
  private lastExecutionJob: ExecutionJob | null = null;
  private currentOrchestration: OrchestrationRun | null = null;
  private currentAgentTasks: AgentTask[] = [];
  private currentAgentEvents: Array<{ sequence: number; event_type: string; data: Record<string, unknown> }> = [];
  private currentAgents: AgentDefinition[] = [];
  private currentPlugins: PluginRecord[] = [];

  public constructor(private readonly dependencies: CommandControllerDependencies) {
    dependencies.view.setHandlers({
      send: (text) => this.sendFromChat(text),
      stop: () => {
        this.stopAll();
      },
      newConversation: () => this.newConversation(),
      signIn: () => this.signIn(),
      selectConversation: (id) => this.selectConversation(id),
      proposalAction: (id, action, note) => this.proposalAction(id, action, note),
    });
  }

  public setTreeProviders(trees: TreeProviders): void {
    this.trees = trees;
  }

  public register(context: vscode.ExtensionContext): void {
    const handlers: Readonly<Record<(typeof YANI_COMMANDS)[number], (...args: unknown[]) => unknown>> = {
      "yani.openChat": (id) =>
        this.run("open chat", async () => {
          if (typeof id === "string") {
            await this.dependencies.chat.selectConversation(id);
          }
          await this.dependencies.view.show();
        }),
      "yani.newConversation": () => this.run("new conversation", () => this.newConversation()),
      "yani.askAboutSelection": () => this.askCustomSelection(),
      "yani.explainSelection": () => this.selectionAction("Explain this selected code.", false),
      "yani.explainCurrentFile": () => this.currentFileAction("Explain the current file.", false),
      "yani.findPossibleBug": () =>
        this.selectionAction(
          "Find possible bugs in this selected code. Distinguish confirmed diagnostics from AI-inferred risks.",
          false,
        ),
      "yani.suggestImprovements": () =>
        this.selectionAction("Suggest maintainable improvements and explain the tradeoffs.", false),
      "yani.suggestRefactor": () =>
        this.selectionAction("Propose a focused refactor for the selected code.", true),
      "yani.addDocumentation": () =>
        this.selectionAction("Propose appropriate documentation for the selected code.", true),
      "yani.generateTests": () =>
        this.selectionAction("Propose focused automated tests for the selected code.", true),
      "yani.askCustomSelection": () => this.askCustomSelection(),
      "yani.explainDiagnostic": () => this.explainDiagnostic(),
      "yani.addFileToContext": (uri) => this.addFileToContext(uri),
      "yani.removeFileFromContext": (uri) => this.removeFileFromContext(uri),
      "yani.reviewProposedChanges": () => this.reviewProposal(),
      "yani.applyApprovedChanges": () => this.applyProposal(),
      "yani.rejectProposedChanges": () => this.rejectCurrentProposal(),
      "yani.revertLastChange": () => this.revertLastChange(),
      "yani.restoreChangeFile": () => this.restoreChangeFile(),
      "yani.openPermissions": () => this.openPermissions(),
      "yani.stopAllOperations": () => {
        this.stopAll();
      },
      "yani.runTests": () => this.runExecutionTemplate("tests"),
      "yani.runLint": () => this.runExecutionTemplate("lint"),
      "yani.runTypeCheck": () => this.runExecutionTemplate("types"),
      "yani.runBuild": () => this.runExecutionTemplate("build"),
      "yani.previewExecutionPlan": () => this.previewExecutionPlan(),
      "yani.approveExecutionPlan": () => this.approveLastExecutionPlan(),
      "yani.rejectExecutionPlan": () => this.rejectLastExecutionPlan(),
      "yani.cancelExecution": () => this.cancelExecution(),
      "yani.openExecutionHistory": () => this.openExecutionHistory(),
      "yani.searchProjectMemory": () => this.searchProjectMemory(),
      "yani.rememberDecision": () => this.rememberDecision(),
      "yani.forgetMemory": () => this.forgetMemory(),
      "yani.openMemoryCenter": () => this.openMemoryCenter(),
      "yani.indexCurrentFile": () => this.indexCurrentFile(),
      "yani.indexSelectedDocumentation": () => this.indexSelectedDocumentation(),
      "yani.showSourcesUsed": () => this.searchProjectMemory(),
      "yani.reindexProjectKnowledge": () => this.reindexProjectKnowledge(),
      "yani.disableProjectMemory": () => this.disableProjectMemory(),
      "yani.signIn": () => this.signIn(),
      "yani.signOut": () => this.signOut(),
      "yani.selectProject": () => this.selectProject(),
      "yani.createProject": () => this.createProject(),
      "yani.viewChangeHistory": () => this.viewChangeHistory(),
      "yani.clearChangeHistory": () => this.clearChangeHistory(),
      "yani.showStatus": () => this.showStatus(),
      "yani.startAgentTeam": () => this.startAgentTeam(),
      "yani.reviewAgentPlan": () => this.reviewAgentPlan(),
      "yani.pauseOrchestration": () => this.changeOrchestration("pause"),
      "yani.resumeOrchestration": () => this.changeOrchestration("resume"),
      "yani.cancelOrchestration": () => this.changeOrchestration("cancel"),
      "yani.retryAgentTask": (taskId) => this.retryAgentTask(typeof taskId === "string" ? taskId : undefined),
      "yani.reassignAgentTask": (taskId) => this.reassignAgentTask(typeof taskId === "string" ? taskId : undefined),
      "yani.resolveAgentConflict": () => this.resolveAgentConflict(),
      "yani.openUnifiedProposal": () => this.openUnifiedProposal(),
      "yani.showAgentActivity": () => this.showAgentActivity(),
      "yani.openPluginCenter": () => this.openPluginCenter(),
      "yani.validatePlugin": () => this.openPluginCenter(),
      "yani.enablePlugin": () => this.togglePlugin(true),
      "yani.disablePlugin": () => this.togglePlugin(false),
      "yani.reviewPluginPermissions": () => this.openPluginCenter(),
      "yani.updatePlugin": () => this.updatePlugin(),
      "yani.rollbackPlugin": () => this.rollbackPlugin(),
      "yani.uninstallPlugin": () => this.uninstallPlugin(),
      "yani.createPluginProject": () => this.createPluginProject(),
      "yani.openOperationsCenter": () => this.openOperationsCenter(),
      "yani.createStagingDeploymentPlan": () => this.createStagingDeploymentPlan(),
      "yani.reviewDeploymentPlan": () => this.openOperationsCenter(),
      "yani.deployStaging": () => this.openOperationsCenter(),
      "yani.viewDeploymentLogs": () => this.openOperationsCenter(),
      "yani.runProductionReadinessCheck": () => this.checkOperationsHealth(),
      "yani.viewServiceHealth": () => this.checkOperationsHealth(),
      "yani.rollbackDeployment": () => this.openOperationsCenter(),
    };
    for (const command of YANI_COMMANDS) {
      context.subscriptions.push(vscode.commands.registerCommand(command, handlers[command]));
    }
  }

  public async initialize(): Promise<void> {
    const state = await this.dependencies.auth.restore();
    await this.authenticationChanged(state);
    if (state.status === "signedIn") {
      await this.dependencies.projects.restore();
      await this.dependencies.chat.refresh();
    }
    await this.dependencies.view.setRestrictedNotice(this.dependencies.capabilities().notice);
    this.refreshTrees();
  }

  public async authenticationChanged(state: AuthenticationState): Promise<void> {
    this.dependencies.statusBar.setAuthentication(state);
    await this.dependencies.view.setAuthentication(state.status);
    this.refreshTrees();
  }

  public projectChanged(): void {
    this.dependencies.statusBar.setProject(this.dependencies.projects.current);
    void this.dependencies.view.setProject(this.dependencies.projects.current);
    this.refreshTrees();
  }

  public projectNodes(): TreeNodeDefinition[] {
    const project = this.dependencies.projects.current;
    const custom = this.dependencies.context.customPaths();
    if (project === undefined) {
      return [
        actionNode("Associate a project", "yani.selectProject", "link"),
        actionNode("Create a backend project", "yani.createProject", "add"),
        ...custom.map((path) => ({ label: path, description: "custom context", icon: "file-code" })),
      ];
    }
    return [
      { label: project.name, description: project.status, icon: "project" },
      { label: project.technology_stack.join(", ") || "No technology stack", icon: "tools" },
      { label: project.decisions ?? "No recorded decisions", icon: "law" },
      ...custom.map((path) => ({ label: path, description: "custom context", icon: "file-code" })),
      actionNode("Change association", "yani.selectProject", "arrow-swap"),
    ];
  }

  public async conversationNodes(): Promise<TreeNodeDefinition[]> {
    if (this.dependencies.auth.state.status !== "signedIn") {
      return [actionNode("Sign in to load conversations", "yani.signIn", "sign-in")];
    }
    const conversations = await this.dependencies.projects.conversations();
    return [
      actionNode("New conversation", "yani.newConversation", "add"),
      ...conversations.map((conversation) => ({
        label: conversation.title,
        description: conversation.id === this.dependencies.chat.conversationId ? "active" : undefined,
        icon: "comment-discussion",
        command: {
          command: "yani.openChat",
          title: "Open conversation",
          arguments: [conversation.id],
        },
      })),
    ];
  }

  public proposalNodes(): TreeNodeDefinition[] {
    const proposals = this.dependencies.proposals.list();
    if (proposals.length === 0) {
      return [{ label: "No proposed changes", description: "Ask Yani to refactor or generate tests" }];
    }
    return proposals.flatMap((proposal) => [
      {
        label: proposal.title,
        description: proposal.status,
        tooltip: `${proposal.summary}\nRisks: ${proposal.risks.join("; ")}`,
        icon: proposal.status === "applied" ? "pass-filled" : "diff",
        command: {
          command: "yani.reviewProposedChanges",
          title: "Review proposed changes",
        },
      },
    ]);
  }

  public permissionNodes(): TreeNodeDefinition[] {
    const permissions: PermissionName[] = [
      "readSelection",
      "readActiveFile",
      "readWorkspace",
      "sendCode",
      "createProposals",
      "writeWorkspace",
      "createFiles",
      "renameFiles",
      "deleteFiles",
    ];
    return [
      ...permissions.map((permission) => ({
        label: permission,
        description: this.dependencies.permissions.behavior(permission),
        icon: this.dependencies.permissions.behavior(permission) === "deny" ? "circle-slash" : "shield",
        command: { command: "yani.openPermissions", title: "Open Yani AI permissions" },
      })),
      actionNode("Stop all operations", "yani.stopAllOperations", "debug-stop"),
    ];
  }

  public executionNodes(): TreeNodeDefinition[] {
    const nodes: TreeNodeDefinition[] = [
      actionNode("Run tests", "yani.runTests", "beaker"),
      actionNode("Run lint", "yani.runLint", "check"),
      actionNode("Run type check", "yani.runTypeCheck", "symbol-type-parameter"),
      actionNode("Run build", "yani.runBuild", "gear"),
      actionNode("Stop all operations", "yani.stopAllOperations", "debug-stop"),
    ];
    if (this.lastExecutionPlan !== null) {
      nodes.unshift({
        label: this.lastExecutionPlan.title,
        description: `${this.lastExecutionPlan.status} · risk ${this.lastExecutionPlan.risk_level}`,
        icon: "terminal",
        command: { command: "yani.previewExecutionPlan", title: "Preview execution plan" },
      });
    }
    if (this.lastExecutionJob !== null) {
      nodes.unshift({
        label: `Job ${this.lastExecutionJob.id.slice(0, 8)}`,
        description: `${this.lastExecutionJob.status} · ${this.lastExecutionJob.runner_type}`,
        icon: this.lastExecutionJob.status === "completed" ? "pass" : "pulse",
        command: { command: "yani.cancelExecution", title: "Cancel execution" },
      });
    }
    if (this.dependencies.auth.state.status !== "signedIn") {
      return [actionNode("Sign in to run approved commands", "yani.signIn", "sign-in"), ...nodes];
    }
    return nodes;
  }

  public async agentNodes(): Promise<TreeNodeDefinition[]> {
    if (this.dependencies.auth.state.status !== "signedIn") {
      return [actionNode("Sign in to use Agent Workspace", "yani.signIn", "sign-in")];
    }
    if (this.currentAgents.length === 0) {
      this.currentAgents = await this.dependencies.api.listAgents();
    }
    return [
      actionNode("Start agent team", "yani.startAgentTeam", "run-all"),
      ...this.currentAgents.map((agent) => ({
        label: agent.name,
        description: `${agent.enabled ? "enabled" : "disabled"} · ${agent.model_name}`,
        icon: agent.enabled ? "person" : "circle-slash",
      })),
    ];
  }

  public async pluginNodes(): Promise<TreeNodeDefinition[]> {
    if (this.dependencies.auth.state.status !== "signedIn") {
      return [actionNode("Sign in to manage plugins", "yani.signIn", "sign-in")];
    }
    if (this.currentPlugins.length === 0) {
      this.currentPlugins = await this.dependencies.api.listPlugins();
    }
    return [
      actionNode("Open Plugin Center", "yani.openPluginCenter", "extensions"),
      actionNode("Create plugin project", "yani.createPluginProject", "new-file"),
      ...this.currentPlugins.map((plugin) => ({
        label: plugin.name,
        description: `${plugin.status} · ${plugin.trust_level} · ${plugin.signature_status}`,
        icon: plugin.enabled ? "pass" : "circle-slash",
      })),
    ];
  }

  public agentTaskNodes(): TreeNodeDefinition[] {
    if (this.currentOrchestration === null) {
      return [actionNode("Start an orchestration to view tasks", "yani.startAgentTeam", "run-all")];
    }
    return [
      { label: this.currentOrchestration.title, description: this.currentOrchestration.status, icon: "organization" },
      ...this.currentAgentTasks.map((task) => ({
        label: task.title,
        description: `${task.status} · ${task.risk_level}`,
        icon: task.status === "completed" ? "pass" : task.status === "failed" ? "error" : "pulse",
        command: { command: "yani.retryAgentTask", title: "Retry agent task", arguments: [task.id] },
      })),
    ];
  }

  public agentReviewNodes(): TreeNodeDefinition[] {
    return this.currentOrchestration === null
      ? [{ label: "No active orchestration", description: "Reviews appear after a plan is started" }]
      : [actionNode("Review agent plan", "yani.reviewAgentPlan", "check-all")];
  }

  public agentConflictNodes(): TreeNodeDefinition[] {
    return this.currentOrchestration === null
      ? [{ label: "No active orchestration", description: "Conflicts pause dependent tasks" }]
      : [actionNode("Resolve agent conflict", "yani.resolveAgentConflict", "warning")];
  }

  public agentActivityNodes(): TreeNodeDefinition[] {
    return this.currentAgentEvents.length === 0
      ? [{ label: "No agent events", description: "Activity will appear while a run is active" }]
      : this.currentAgentEvents.slice(-30).map((event) => ({
          label: event.event_type,
          description: JSON.stringify(event.data),
          icon: "pulse",
        }));
  }

  public unifiedProposalNodes(): TreeNodeDefinition[] {
    return this.currentOrchestration === null
      ? [{ label: "No unified proposal", description: "Complete an orchestration to assemble a result" }]
      : [actionNode("Open unified proposal", "yani.openUnifiedProposal", "diff")];
  }

  public async memoryNodes(): Promise<TreeNodeDefinition[]> {
    const project = this.dependencies.projects.current;
    if (project === undefined || this.dependencies.auth.state.status !== "signedIn") {
      return [actionNode("Associate a project and sign in", "yani.selectProject", "link")];
    }
    const memories = await this.dependencies.api.listMemory(project.id);
    return [
      actionNode("Search project memory", "yani.searchProjectMemory", "search"),
      actionNode("Remember a decision", "yani.rememberDecision", "add"),
      actionNode("Disable project memory", "yani.disableProjectMemory", "circle-slash"),
      ...memories.slice(0, 30).map((memory) => ({
        label: memory.title,
        description: `${memory.status}${memory.is_pinned ? " · pinned" : ""}`,
        icon: memory.is_pinned ? "star-full" : "book",
      })),
    ];
  }

  public async knowledgeNodes(): Promise<TreeNodeDefinition[]> {
    const project = this.dependencies.projects.current;
    if (project === undefined || this.dependencies.auth.state.status !== "signedIn") {
      return [actionNode("Associate a project and sign in", "yani.selectProject", "link")];
    }
    const documents = await this.dependencies.api.listKnowledgeDocuments(project.id);
    return [
      actionNode("Index current file", "yani.indexCurrentFile", "file-add"),
      actionNode("Reindex project knowledge", "yani.reindexProjectKnowledge", "refresh"),
      ...documents.slice(0, 30).map((document) => ({ label: document.filename, description: `${document.status} · ${document.chunk_count} chunks`, icon: "file-text" })),
    ];
  }

  private async sendFromChat(text: string): Promise<void> {
    await this.run("chat", async () => {
      this.requireSignedIn();
      this.requireProject();
      const mode = vscode.workspace
        .getConfiguration("yani")
        .get<ContextMode>("defaultContextMode", "selection");
      const bundle = vscode.workspace.isTrusted ? await this.dependencies.context.collect(mode) : undefined;
      if (bundle !== undefined && bundle.items.length > 0) {
        await this.requireReadPermission(mode);
        await this.dependencies.permissions.require("sendCode", "Send the reviewed code context to Yani AI");
        if (!(await this.dependencies.context.confirm(bundle))) {
          return;
        }
      }
      await this.dependencies.chat.send(text, { context: bundle });
    });
  }

  private async selectionAction(question: string, expectsProposal: boolean): Promise<void> {
    await this.run("selection action", async () => {
      this.requireSignedIn();
      this.requireProject();
      this.requireTrustedWorkspace();
      await this.dependencies.permissions.require("readSelection", "Read the selected code");
      await this.dependencies.permissions.require("sendCode", "Send selected code to the Yani AI backend");
      if (expectsProposal) {
        await this.dependencies.permissions.require("createProposals", "Create a change proposal");
      }
      const bundle = await this.dependencies.context.collect("selection");
      if (bundle.items.length === 0) {
        throw new Error("Select code in the active editor first");
      }
      if (!(await this.dependencies.context.confirm(bundle))) {
        return;
      }
      await this.dependencies.chat.send(question, { context: bundle, expectsProposal });
    });
  }

  private async currentFileAction(question: string, expectsProposal: boolean): Promise<void> {
    await this.run("current file action", async () => {
      this.requireSignedIn();
      this.requireProject();
      this.requireTrustedWorkspace();
      await this.dependencies.permissions.require("readActiveFile", "Read the active file");
      await this.dependencies.permissions.require("sendCode", "Send the active file to Yani AI");
      const bundle = await this.dependencies.context.collect("currentFile");
      if (bundle.items.length === 0) {
        throw new Error("Open a text file first");
      }
      if (!(await this.dependencies.context.confirm(bundle))) {
        return;
      }
      await this.dependencies.chat.send(question, { context: bundle, expectsProposal });
    });
  }

  private async askCustomSelection(): Promise<void> {
    const question = await vscode.window.showInputBox({
      title: "Ask Yani AI about selected code",
      prompt: "Ask a focused engineering question",
      ignoreFocusOut: true,
      validateInput: (value) => (value.trim() ? undefined : "Enter a question"),
    });
    if (question !== undefined) {
      await this.selectionAction(question, false);
    }
  }

  private async explainDiagnostic(): Promise<void> {
    await this.run("diagnostic action", async () => {
      const editor = vscode.window.activeTextEditor;
      if (editor === undefined) {
        throw new Error("Open a file with a diagnostic first");
      }
      const diagnostics = vscode.languages.getDiagnostics(editor.document.uri);
      const selected = await vscode.window.showQuickPick(
        diagnostics.map((diagnostic) => ({
          label: diagnostic.message,
          description: `${diagnostic.source ?? "compiler"} · ${vscode.DiagnosticSeverity[diagnostic.severity]}`,
          diagnostic,
        })),
        { title: "Choose a diagnostic" },
      );
      if (selected === undefined) {
        return;
      }
      const action = await vscode.window.showQuickPick(
        ["Explain", "Propose a fix", "Likely root causes", "Debugging plan"],
        { title: "Diagnostic action" },
      );
      if (action === undefined) {
        return;
      }
      const inferredNotice =
        "Treat the supplied diagnostic as compiler/linter evidence; label any additional AI-inferred issue as unconfirmed.";
      await this.currentFileAction(
        `${action} for this ${selected.description}: ${selected.label}. ${inferredNotice}`,
        action === "Propose a fix",
      );
    });
  }

  private async signIn(): Promise<void> {
    await this.run("sign in", async () => {
      const email = await vscode.window.showInputBox({
        title: "Sign in to Yani AI",
        prompt: "Email address",
        ignoreFocusOut: true,
      });
      if (email === undefined) {
        return;
      }
      const password = await vscode.window.showInputBox({
        title: "Sign in to Yani AI",
        prompt: "Password",
        password: true,
        ignoreFocusOut: true,
      });
      if (password === undefined) {
        return;
      }
      await this.dependencies.auth.signIn(email, password);
      await this.authenticationChanged(this.dependencies.auth.state);
      await this.dependencies.projects.restore();
      await this.dependencies.chat.refresh();
      await vscode.window.showInformationMessage("Signed in to Yani AI.");
    });
  }

  private async signOut(): Promise<void> {
    await this.dependencies.auth.signOut();
    await this.dependencies.projects.clear();
    this.dependencies.proposals.clear();
    await this.authenticationChanged(this.dependencies.auth.state);
    await this.dependencies.chat.refresh();
    await vscode.window.showInformationMessage("Signed out of Yani AI.");
  }

  private async selectProject(): Promise<void> {
    await this.run("select project", async () => {
      this.requireSignedIn();
      const projects = await this.dependencies.projects.list();
      const selected = await vscode.window.showQuickPick(
        projects.map((project) => ({
          label: project.name,
          description: project.status,
          detail: project.description ?? undefined,
          project,
        })),
        { title: "Associate this workspace with a Yani AI project" },
      );
      if (selected === undefined) {
        return;
      }
      await this.dependencies.projects.select(selected.project);
      await this.dependencies.chat.refresh();
    });
  }

  private async createProject(): Promise<void> {
    await this.run("create project", async () => {
      this.requireSignedIn();
      const name = await vscode.window.showInputBox({
        title: "Create Yani AI project",
        prompt: "Project name",
        validateInput: (value) => (value.trim() ? undefined : "Enter a project name"),
      });
      if (name === undefined) {
        return;
      }
      const description = await vscode.window.showInputBox({
        title: "Create Yani AI project",
        prompt: "Short description (optional)",
      });
      await this.dependencies.projects.create({
        name: name.trim(),
        ...(description?.trim() ? { description: description.trim() } : {}),
        technology_stack: [],
        stage: "development",
        learning_mode: false,
      });
      await this.dependencies.chat.refresh();
    });
  }

  private async newConversation(): Promise<void> {
    this.requireSignedIn();
    this.requireProject();
    const title = await vscode.window.showInputBox({
      title: "New Yani AI conversation",
      value: "New engineering conversation",
      validateInput: (value) => (value.trim() ? undefined : "Enter a title"),
    });
    if (title !== undefined) {
      await this.dependencies.chat.newConversation(title.trim());
      await this.dependencies.view.show();
      this.refreshTrees();
    }
  }

  private async selectConversation(id: string): Promise<void> {
    await this.run("select conversation", () => this.dependencies.chat.selectConversation(id));
  }

  private async proposalAction(
    id: string,
    action: "approve" | "modify" | "reject" | "discuss",
    note?: string,
  ): Promise<void> {
    await this.run("proposal decision", async () => {
      const proposal = this.dependencies.proposals.list().find((item) => item.proposal_id === id);
      if (proposal === undefined) {
        throw new Error("The proposal is no longer available");
      }
      if (action === "approve") {
        const approved = this.dependencies.proposals.setStatus(id, "approved");
        if (approved !== undefined) {
          await this.dependencies.view.showProposal(approved);
          await this.reviewProposal();
        }
      } else if (action === "reject") {
        this.dependencies.proposals.setStatus(id, "rejected");
        await vscode.window.showInformationMessage("Proposal rejected. No workspace files were changed.");
      } else {
        this.dependencies.proposals.setStatus(id, "modified");
        const instruction =
          action === "modify"
            ? `Modify proposal ${id}: ${note?.trim() || "Ask what should change."}`
            : `Discuss proposal ${id} without changing files. Explain its tradeoffs and ask what to do next.`;
        await this.dependencies.chat.send(instruction);
      }
      this.refreshTrees();
    });
  }

  private async reviewProposal(): Promise<void> {
    await this.run("review proposal", async () => {
      const proposal = this.requireProposal();
      const validation = await validateProposal(
        proposal,
        this.dependencies.proposalWorkspace,
        this.dependencies.capabilities(),
      );
      if (!validation.valid) {
        throw new Error(`Proposal validation failed:\n${validation.errors.join("\n")}`);
      }
      this.dependencies.logger.info("Proposal preview opened", {
        operation: "proposal.review",
        proposalId: proposal.proposal_id,
        fileCount: validation.affectedFiles.length,
      });
      await this.dependencies.preview.review(proposal);
    });
  }

  private async applyProposal(): Promise<void> {
    await this.run("apply proposal", async () => {
      const proposal = this.requireProposal();
      if (proposal.status !== "approved") {
        throw new Error("Approve the proposal before applying it");
      }
      const validation = await validateProposal(
        proposal,
        this.dependencies.proposalWorkspace,
        this.dependencies.capabilities(),
      );
      if (!validation.valid) {
        throw new Error(`Proposal validation failed:\n${validation.errors.join("\n")}`);
      }
      const choice = await vscode.window.showWarningMessage(
        `Apply approved proposal to ${validation.affectedFiles.length} file(s)?`,
        { modal: true, detail: validation.affectedFiles.join("\n") },
        "Apply approved changes",
      );
      if (choice !== "Apply approved changes") {
        return;
      }
      this.dependencies.logger.info("Approved proposal apply confirmed", {
        operation: "proposal.apply",
        proposalId: proposal.proposal_id,
        fileCount: validation.affectedFiles.length,
      });
      const operation = this.dependencies.operations.begin();
      try {
        if (!this.dependencies.operations.isCurrent(operation.generation)) {
          return;
        }
        await this.dependencies.applier.apply(proposal);
        this.dependencies.proposals.setStatus(proposal.proposal_id, "applied");
        await vscode.window.showInformationMessage(
          `Applied ${validation.affectedFiles.length} approved file change(s). Git remains the preferred permanent history.`,
        );
      } finally {
        operation.finish();
      }
      this.refreshTrees();
    });
  }

  private async rejectCurrentProposal(): Promise<void> {
    const proposal = this.requireProposal();
    this.dependencies.proposals.setStatus(proposal.proposal_id, "rejected");
    await vscode.window.showInformationMessage("Proposal rejected. No workspace files were changed.");
    this.refreshTrees();
  }

  private async revertLastChange(): Promise<void> {
    await this.run("revert change", async () => {
      this.requireTrustedWorkspace();
      const latest = this.dependencies.history.latest();
      if (latest === undefined) {
        throw new Error("There is no Yani AI change to revert");
      }
      const choice = await vscode.window.showWarningMessage(
        `Revert Yani AI change “${latest.title}”?`,
        { modal: true, detail: latest.snapshots.map((snapshot) => snapshot.path).join("\n") },
        "Revert change",
      );
      if (choice === "Revert change") {
        await this.dependencies.applier.revertLast();
        await vscode.window.showInformationMessage("The last Yani AI change was reverted.");
      }
    });
  }

  private async viewChangeHistory(): Promise<void> {
    const history = this.dependencies.history.list();
    await vscode.window.showQuickPick(
      history.map((record) => ({
        label: record.title,
        description: new Date(record.appliedAt).toLocaleString(),
        detail: record.snapshots.map((snapshot) => snapshot.path).join(", "),
      })),
      { title: "Yani AI local change history (Git is preferred for permanent history)" },
    );
  }

  private async restoreChangeFile(): Promise<void> {
    await this.run("restore history file", async () => {
      this.requireTrustedWorkspace();
      const record = await vscode.window.showQuickPick(
        this.dependencies.history.list().map((item) => ({
          label: item.title,
          description: new Date(item.appliedAt).toLocaleString(),
          item,
        })),
        { title: "Choose a Yani AI change" },
      );
      if (record === undefined) {
        return;
      }
      const snapshot = await vscode.window.showQuickPick(
        record.item.snapshots.map((item) => ({ label: item.path, item })),
        { title: "Choose a file to restore" },
      );
      if (snapshot === undefined) {
        return;
      }
      const choice = await vscode.window.showWarningMessage(
        `Restore ${snapshot.item.path} from Yani AI change history?`,
        { modal: true },
        "Restore file",
      );
      if (choice === "Restore file") {
        await this.dependencies.applier.restoreFile(record.item.id, snapshot.item.path);
        await vscode.window.showInformationMessage(`Restored ${snapshot.item.path}.`);
      }
    });
  }

  private async clearChangeHistory(): Promise<void> {
    const choice = await vscode.window.showWarningMessage(
      "Clear Yani AI local change history? This does not change workspace files or Git history.",
      { modal: true },
      "Clear history",
    );
    if (choice === "Clear history") {
      await this.dependencies.history.clear();
    }
  }

  private async addFileToContext(value: unknown): Promise<void> {
    if (!(value instanceof vscode.Uri)) {
      throw new Error("Choose a workspace file in Explorer");
    }
    this.requireTrustedWorkspace();
    await this.dependencies.permissions.require("readWorkspace", "Add a file to custom context");
    await this.dependencies.context.add(value);
    this.refreshTrees();
  }

  private async removeFileFromContext(value: unknown): Promise<void> {
    if (!(value instanceof vscode.Uri)) {
      throw new Error("Choose a workspace file in Explorer");
    }
    await this.dependencies.context.remove(value);
    this.refreshTrees();
  }

  private async openPermissions(): Promise<void> {
    await vscode.commands.executeCommand(
      "workbench.action.openSettings",
      "@ext:yani-ai.yani-ai yani.permissions",
    );
  }

  private stopAll(): void {
    this.dependencies.operations.stopAll();
    this.dependencies.clearTemporaryState();
    void this.dependencies.view.setBusy(false);
    void vscode.window.showInformationMessage("Stopped all Yani AI operations and cleared temporary state.");
    this.refreshTrees();
  }

  private async runExecutionTemplate(template: "tests" | "lint" | "types" | "build"): Promise<void> {
    await this.run(`run ${template}`, async () => {
      this.requireSignedIn();
      this.requireProject();
      const project = this.dependencies.projects.current!;
      const runnerType = await this.chooseExecutionRunner();
      const payload = this.buildExecutionPlanPayload(template);
      const plan = await this.dependencies.api.createExecutionPlan({
        project_id: project.id,
        conversation_id: this.dependencies.chat.conversationId ?? null,
        title: `Run ${template}`,
        purpose: `Run ${template} for project ${project.name}`,
        commands: payload.commands,
        resource_limits: payload.resource_limits,
        runner_type: runnerType,
      });
      this.lastExecutionPlan = plan;
      this.lastExecutionJob = null;
      this.refreshTrees();
      const action = await vscode.window.showInformationMessage(
        `Execution plan created for ${template}. Preview or approve to continue.`,
        "Preview",
        "Approve",
        "Reject",
      );
      if (action === "Preview") {
        await this.previewExecutionPlan();
      } else if (action === "Approve") {
        await this.approveLastExecutionPlan();
      } else if (action === "Reject") {
        await this.rejectLastExecutionPlan();
      }
    });
  }

  private buildExecutionPlanPayload(template: "tests" | "lint" | "types" | "build") {
    const commandMap: Record<
      "tests" | "lint" | "types" | "build",
      {
        executable: string;
        arguments: string[];
        expected_output: string;
        timeout_seconds: number;
      }
    > = {
      tests: {
        executable: "npm",
        arguments: ["run", "test"],
        expected_output: "All tests passed",
        timeout_seconds: 900,
      },
      lint: {
        executable: "npm",
        arguments: ["run", "lint"],
        expected_output: "No lint errors",
        timeout_seconds: 600,
      },
      types: {
        executable: "npm",
        arguments: ["run", "typecheck"],
        expected_output: "No type errors",
        timeout_seconds: 600,
      },
      build: {
        executable: "npm",
        arguments: ["run", "package"],
        expected_output: "Build completed successfully",
        timeout_seconds: 900,
      },
    };
    const command = commandMap[template];
    return {
      commands: [
        {
          executable: command.executable,
          arguments: command.arguments,
          working_directory: ".",
          environment_variable_names: [],
          expected_output: command.expected_output,
          expected_changes: [],
          timeout_seconds: command.timeout_seconds,
          network: { required: false, reason: null, allowed_hosts: [], credentials_required: false },
          execution_order: 0,
          stop_plan_on_failure: true,
        },
      ],
      resource_limits: {
        cpu_count: 1,
        memory_mb: 2048,
        process_count: 16,
        output_bytes: 10_485_760,
      },
    };
  }

  private async chooseExecutionRunner(): Promise<"mock" | "local" | "docker"> {
    const capabilities = await this.dependencies.api.getExecutionCapabilities();
    const preferred: Array<"mock" | "local" | "docker"> = ["mock", "local", "docker"];
    const available = capabilities.filter((capability) => capability.available).map((capability) => capability.runner_type);
    for (const runnerType of preferred) {
      if (available.includes(runnerType)) {
        return runnerType;
      }
    }
    throw new Error("No available execution runner is configured on the backend.");
  }

  private requireExecutionPlan(): ExecutionPlan {
    const plan = this.lastExecutionPlan;
    if (plan === null) {
      throw new Error("No execution plan is available. Create or select a plan first.");
    }
    return plan;
  }

  private requireExecutionJob(): ExecutionJob {
    const job = this.lastExecutionJob;
    if (job === null) {
      throw new Error("No execution job is currently available.");
    }
    return job;
  }

  private async previewExecutionPlan(): Promise<void> {
    await this.run("preview execution plan", async () => {
      const plan = this.requireExecutionPlan();
      const selected = await vscode.window.showQuickPick(
        plan.commands.map((command) => ({
          label: `${command.executable} ${command.arguments.join(" ")}`,
          description: `Working directory: ${command.working_directory}`,
          detail: command.expected_output,
        })),
        {
          title: `Preview execution plan ${plan.title}`,
          canPickMany: false,
        },
      );
      if (selected === undefined) {
        return;
      }
      void vscode.window.showInformationMessage(
        `Selected command: ${selected.label}. Use Approve Execution Plan or Reject Execution Plan next.`,
      );
    });
  }

  private async approveLastExecutionPlan(): Promise<void> {
    await this.run("approve execution plan", async () => {
      const plan = this.requireExecutionPlan();
      const approved = await this.dependencies.api.approveExecutionPlan(plan.id);
      this.lastExecutionPlan = approved;
      const runnerType = await this.chooseExecutionRunner();
      const job = await this.dependencies.api.queueExecution(approved.id, runnerType);
      this.lastExecutionJob = job;
      this.refreshTrees();
      void vscode.window.showInformationMessage(`Execution plan approved and queued as job ${job.id}.`);
      await this.streamExecutionJob(job);
    });
  }

  private async rejectLastExecutionPlan(): Promise<void> {
    await this.run("reject execution plan", async () => {
      const plan = this.requireExecutionPlan();
      await this.dependencies.api.rejectExecutionPlan(plan.id);
      this.lastExecutionPlan = null;
      this.refreshTrees();
      await vscode.window.showInformationMessage("Execution plan rejected.");
    });
  }

  private async cancelExecution(): Promise<void> {
    await this.run("cancel execution", async () => {
      const job = this.requireExecutionJob();
      await this.dependencies.api.cancelExecution(job.id);
      await vscode.window.showInformationMessage(`Cancelled execution job ${job.id}.`);
      this.lastExecutionJob = null;
      this.refreshTrees();
    });
  }

  private async openExecutionHistory(): Promise<void> {
    await this.run("open execution history", async () => {
      this.requireSignedIn();
      this.requireProject();
      const project = this.dependencies.projects.current!;
      const history = await this.dependencies.api.getExecutionHistory(project.id, 20);
      if (history.length === 0) {
        await vscode.window.showInformationMessage("No execution history is available for the current project.");
        return;
      }
      const selected = await vscode.window.showQuickPick(
        history.map((job) => ({
          label: `${job.status} · ${job.id}`,
          description: `Plan ${job.plan_id}`,
          detail: `Started ${job.started_at ?? "not started"}, finished ${job.completed_at ?? "not completed"}`,
          job,
        })),
        { title: "Execution history", canPickMany: false },
      );
      if (selected === undefined) {
        return;
      }
      this.lastExecutionJob = selected.job;
      await vscode.window.showInformationMessage(
        `Selected job ${selected.job.id} status ${selected.job.status}. Use Cancel Execution to stop it if needed.`,
      );
    });
  }

  private async streamExecutionJob(job: ExecutionJob): Promise<void> {
    const operation = this.dependencies.operations.begin();
    try {
      await this.dependencies.api.streamExecution(job.id, operation.signal, (event) => {
        this.dependencies.logger.info("Execution event", {
          operation: "execution.event",
          jobId: job.id,
          event: event.event,
          content: event.content,
        });
      });
      if (!this.dependencies.operations.isCurrent(operation.generation)) {
        return;
      }
      void vscode.window.showInformationMessage(`Execution job ${job.id} completed.`);
    } catch (error) {
      if (operation.signal.aborted) {
        await vscode.window.showInformationMessage(`Execution streaming for job ${job.id} was cancelled.`);
      } else {
        throw error;
      }
    }
  }

  private async searchProjectMemory(): Promise<void> {
    await this.run("search project memory", async () => {
      this.requireSignedIn();
      this.requireProject();
      const query = await vscode.window.showInputBox({ title: "Search Yani project memory", prompt: "Search approved memories and indexed sources" });
      if (!query?.trim()) return;
      const result = await this.dependencies.api.searchMemory(this.dependencies.projects.current!.id, query);
      if (result.citations.length === 0) {
        await vscode.window.showInformationMessage("No authorized memory sources matched that query.");
        return;
      }
      await vscode.window.showQuickPick(result.citations.map((citation) => ({ label: citation.title, description: citation.relative_path ?? citation.status ?? citation.kind, detail: citation.start_line ? `Line ${citation.start_line}` : undefined })), { title: `${result.selected_count} sources used`, canPickMany: false });
    });
  }

  private async rememberDecision(): Promise<void> {
    await this.run("remember decision", async () => {
      this.requireSignedIn();
      this.requireProject();
      const content = await vscode.window.showInputBox({ title: "Remember an approved decision", prompt: "Only store information you want Yani AI to reuse" });
      if (!content?.trim()) return;
      const title = await vscode.window.showInputBox({ title: "Decision title", value: "Approved engineering decision" });
      if (!title?.trim()) return;
      await this.dependencies.api.createMemory({ project_id: this.dependencies.projects.current!.id, title, content, memory_type: "architecture_decision", explicit_remember: true });
      this.trees?.memory?.refresh();
      await vscode.window.showInformationMessage("Decision saved to project memory.");
    });
  }

  private async forgetMemory(): Promise<void> {
    await this.run("forget memory", async () => {
      this.requireSignedIn();
      this.requireProject();
      const memories = await this.dependencies.api.listMemory(this.dependencies.projects.current!.id);
      const selected = await vscode.window.showQuickPick(memories.map((memory) => ({ label: memory.title, description: memory.status, memory })), { title: "Forget project memory" });
      if (!selected) return;
      const confirmation = await vscode.window.showWarningMessage(`Delete “${selected.memory.title}” from retrieval?`, { modal: true }, "Delete memory");
      if (confirmation !== "Delete memory") return;
      await this.dependencies.api.deleteMemory(selected.memory.id);
      this.trees?.memory?.refresh();
    });
  }

  private async openMemoryCenter(): Promise<void> {
    await this.run("open memory center", async () => {
      await vscode.commands.executeCommand("workbench.view.extension.yani");
      await vscode.window.showInformationMessage("Open the Project Memory and Knowledge views in the Yani AI activity bar.");
    });
  }

  private async indexCurrentFile(): Promise<void> {
    await this.run("index current file", async () => {
      this.requireSignedIn();
      this.requireProject();
      this.requireTrustedWorkspace();
      await this.dependencies.permissions.require("readActiveFile", "Read the current file for approved indexing");
      const editor = vscode.window.activeTextEditor;
      if (!editor) throw new Error("Open a text file before indexing it");
      const relativePath = vscode.workspace.asRelativePath(editor.document.uri, false);
      await this.dependencies.api.ingestKnowledgeDocument({ project_id: this.dependencies.projects.current!.id, relative_path: relativePath, filename: editor.document.fileName.split(/[\\/]/).pop(), media_type: editor.document.languageId || "text/plain", content: editor.document.getText() });
      this.trees?.knowledge?.refresh();
      await vscode.window.showInformationMessage(`Indexed ${relativePath}.`);
    });
  }

  private async indexSelectedDocumentation(): Promise<void> {
    await this.indexCurrentFile();
  }

  private async reindexProjectKnowledge(): Promise<void> {
    await this.run("reindex project knowledge", async () => {
      this.requireSignedIn();
      this.requireProject();
      await vscode.window.showInformationMessage("Reindexing requires selecting each approved source; Yani AI never scans the entire workspace automatically.");
    });
  }

  private async disableProjectMemory(): Promise<void> {
    await this.run("disable project memory", async () => {
      this.requireSignedIn();
      this.requireProject();
      const choice = await vscode.window.showWarningMessage("Disable retrieval of project memory for this project?", { modal: true }, "Disable");
      if (choice !== "Disable") return;
      await this.dependencies.api.updateMemoryPolicy(this.dependencies.projects.current!.id, { memory_enabled: false, allow_project_memory: false });
      await vscode.window.showInformationMessage("Project memory retrieval is disabled.");
    });
  }

  private async showStatus(): Promise<void> {
    const auth = this.dependencies.auth.state.status;
    const project = this.dependencies.projects.current?.name ?? "no project";
    const mode = this.dependencies.capabilities().notice ?? "full workspace mode";
    await vscode.window.showInformationMessage(`Yani AI: ${auth}; ${project}; ${mode}.`);
  }

  private async openPluginCenter(): Promise<void> {
    await this.run("open plugin center", async () => {
      this.requireSignedIn();
      this.currentPlugins = await this.dependencies.api.listPlugins();
      this.trees?.plugins?.refresh();
      await vscode.commands.executeCommand("workbench.view.extension.yani");
      await vscode.window.showInformationMessage("Review installed plugins and permissions in the Yani AI Plugin Center.");
    });
  }

  private async openOperationsCenter(): Promise<void> {
    await this.run("open operations center", async () => {
      this.requireSignedIn();
      await vscode.commands.executeCommand("workbench.view.extension.yani");
      await vscode.window.showInformationMessage("Review deployment plans, approvals, health, and backups in the Operations Center.");
    });
  }

  private async checkOperationsHealth(): Promise<void> {
    await this.run("operations health", async () => {
      this.requireSignedIn();
      const health = await this.dependencies.api.getOperationsHealth();
      const status = typeof health.status === "string" ? health.status : "unknown";
      await vscode.window.showInformationMessage(`Yani operations health: ${status}.`);
    });
  }

  private async createStagingDeploymentPlan(): Promise<void> {
    await this.run("create staging deployment plan", async () => {
      this.requireSignedIn();
      const environments = await this.dependencies.api.listOperationEnvironments();
      const releases = await this.dependencies.api.listReleases();
      const environment = environments.find((item) => item.environment_type === "staging") ?? environments[0];
      const release = releases[0];
      if (!environment || !release) throw new Error("A staging environment and release are required");
      const purpose = await vscode.window.showInputBox({ prompt: "Purpose for the staging deployment plan" });
      if (!purpose) return;
      const plan = await this.dependencies.api.createDeploymentPlan({ environment_id: environment.id, release_id: release.id, purpose, rollback_plan: "Restore the previous immutable release." });
      const planIdentifier = typeof plan.id === "string" ? plan.id : "created";
      await vscode.window.showInformationMessage(`Deployment plan ${planIdentifier} is awaiting review.`);
    });
  }

  private async togglePlugin(enabled: boolean): Promise<void> {
    await this.run(enabled ? "enable plugin" : "disable plugin", async () => {
      this.requireSignedIn();
      if (this.currentPlugins.length === 0) this.currentPlugins = await this.dependencies.api.listPlugins();
      const selected = await vscode.window.showQuickPick(this.currentPlugins.map((plugin) => ({ label: plugin.name, description: plugin.status, plugin })), { title: enabled ? "Enable plugin" : "Disable plugin" });
      if (!selected) return;
      await this.dependencies.api.setPluginEnabled(selected.plugin.plugin_id, enabled);
      this.currentPlugins = await this.dependencies.api.listPlugins();
      this.trees?.plugins?.refresh();
    });
  }

  private async uninstallPlugin(): Promise<void> {
    await this.run("uninstall plugin", async () => {
      this.requireSignedIn();
      if (this.currentPlugins.length === 0) this.currentPlugins = await this.dependencies.api.listPlugins();
      const selected = await vscode.window.showQuickPick(this.currentPlugins.map((plugin) => ({ label: plugin.name, plugin })), { title: "Uninstall plugin" });
      if (!selected) return;
      const confirmation = await vscode.window.showWarningMessage(`Uninstall ${selected.plugin.name}? Plugin data is retained by default.`, { modal: true }, "Uninstall");
      if (confirmation !== "Uninstall") return;
      await this.dependencies.api.uninstallPlugin(selected.plugin.plugin_id);
      this.currentPlugins = await this.dependencies.api.listPlugins();
      this.trees?.plugins?.refresh();
    });
  }

  private async updatePlugin(): Promise<void> {
    await this.run("update plugin", async () => {
      this.requireSignedIn();
      const updates = await this.dependencies.api.listPluginUpdates();
      if (updates.length === 0) {
        await vscode.window.showInformationMessage("No plugin updates are available.");
        return;
      }
      const selected = await vscode.window.showQuickPick(updates.map((plugin) => ({ label: plugin.name, description: `Installed ${plugin.version} · update available`, plugin })), { title: "Select plugin update" });
      if (!selected) return;
      const metadata = await this.dependencies.api.getPluginCatalogMetadata();
      const targets = ((metadata.targets as { signed?: { targets?: Record<string, { custom?: Record<string, unknown> }> } } | undefined)?.signed?.targets ?? {});
      const target = targets[selected.plugin.plugin_id]?.custom;
      if (!target || typeof target.manifest !== "object" || target.manifest === null) {
        await vscode.window.showWarningMessage("The catalog update has no validated manifest or permission-difference data.");
        return;
      }
      const version = typeof target.version === "string" ? target.version : "unknown";
      const notes = typeof target.release_notes === "string" ? target.release_notes : "No release notes provided.";
      const confirmation = await vscode.window.showWarningMessage(`Update ${selected.plugin.name} to ${version}? ${notes}`, { modal: true }, "Review update");
      if (confirmation !== "Review update") return;
      await this.dependencies.api.updatePlugin(selected.plugin.plugin_id, { manifest: target.manifest, approved: false });
      await vscode.window.showInformationMessage("Update plan created. Review permissions and migrations in the Plugin Center before approval.");
      await this.openPluginCenter();
    });
  }

  private async rollbackPlugin(): Promise<void> {
    await this.run("rollback plugin", async () => {
      this.requireSignedIn();
      if (this.currentPlugins.length === 0) this.currentPlugins = await this.dependencies.api.listPlugins();
      const selected = await vscode.window.showQuickPick(this.currentPlugins.map((plugin) => ({ label: plugin.name, description: plugin.version, plugin })), { title: "Select plugin rollback" });
      if (!selected) return;
      const confirmation = await vscode.window.showWarningMessage(`Rollback ${selected.plugin.name} to its retained version?`, { modal: true }, "Rollback");
      if (confirmation !== "Rollback") return;
      await this.dependencies.api.rollbackPlugin(selected.plugin.plugin_id);
      this.currentPlugins = await this.dependencies.api.listPlugins();
      this.trees?.plugins?.refresh();
    });
  }

  private async createPluginProject(): Promise<void> {
    await this.run("create plugin project", async () => {
      const folder = await vscode.window.showOpenDialog({ canSelectFolders: true, canSelectFiles: false, openLabel: "Create plugin in folder" });
      if (!folder?.[0]) return;
      const uri = vscode.Uri.joinPath(folder[0], "plugin.json");
      const manifest = JSON.stringify({ manifest_version: "1.0", plugin_id: "com.example.yani-plugin", name: "Yani Plugin", version: "0.1.0", description: "A Yani declarative plugin", publisher: "local", license: "UNLICENSED", entrypoint: "plugin.json", runtime: "declarative", capabilities: [], permissions: [] }, null, 2);
      await vscode.workspace.fs.writeFile(uri, Buffer.from(manifest, "utf8"));
      await vscode.window.showTextDocument(uri);
    });
  }

  private async startAgentTeam(): Promise<void> {
    await this.run("start agent team", async () => {
      this.requireSignedIn();
      this.requireProject();
      const objective = await vscode.window.showInputBox({
        title: "Start Yani specialist team",
        prompt: "Describe the engineering request; the backend will create a bounded task graph.",
        validateInput: (value) => value.trim() ? undefined : "An objective is required",
      });
      if (!objective?.trim()) return;
      const run = await this.dependencies.api.createOrchestration({
        project_id: this.dependencies.projects.current!.id,
        title: objective.trim().slice(0, 120),
        objective: objective.trim(),
        mode: "proposal",
        maximum_concurrent_agents: 3,
      });
      this.currentOrchestration = run;
      this.currentAgentTasks = await this.dependencies.api.listAgentTasks(run.id);
      this.currentAgentEvents = await this.dependencies.api.listOrchestrationEvents(run.id);
      this.refreshAgentTrees();
      await vscode.window.showInformationMessage(
        `Agent plan created with ${this.currentAgentTasks.length} tasks. Review it before approval.`,
        "Review plan",
      ).then((choice) => choice === "Review plan" ? this.reviewAgentPlan() : undefined);
    });
  }

  private async reviewAgentPlan(): Promise<void> {
    await this.run("review agent plan", async () => {
      if (this.currentOrchestration === null) throw new Error("Start an agent team first");
      const lines = this.currentAgentTasks.map((task) => `${task.title} · ${task.status} · ${task.risk_level}`);
      const choice = await vscode.window.showQuickPick(
        [
          { label: "Approve and start", action: "approve" },
          { label: "Request changes", action: "changes" },
          { label: "Keep plan paused", action: "pause" },
          ...lines.map((label) => ({ label, action: "task" })),
        ],
        { title: `Agent plan · ${this.currentOrchestration.title}`, placeHolder: lines.join("\n") },
      );
      if (choice?.action === "approve") {
        this.currentOrchestration = await this.dependencies.api.approveOrchestration(this.currentOrchestration.id);
        void this.streamAgentRun(this.currentOrchestration.id);
      } else if (choice?.action === "changes") {
        const feedback = await vscode.window.showInputBox({ title: "Request changes", prompt: "What should the Lead Orchestrator revise?" });
        if (feedback?.trim()) this.currentOrchestration = await this.dependencies.api.requestOrchestrationChanges(this.currentOrchestration.id, feedback.trim());
      }
      await this.refreshOrchestrationState();
    });
  }

  private async changeOrchestration(action: "pause" | "resume" | "cancel"): Promise<void> {
    await this.run(`${action} orchestration`, async () => {
      if (this.currentOrchestration === null) throw new Error("There is no active orchestration");
      const id = this.currentOrchestration.id;
      this.currentOrchestration = action === "pause"
        ? await this.dependencies.api.pauseOrchestration(id)
        : action === "resume"
          ? await this.dependencies.api.resumeOrchestration(id)
          : await this.dependencies.api.cancelOrchestration(id);
      await this.refreshOrchestrationState();
    });
  }

  private async retryAgentTask(taskId?: string): Promise<void> {
    await this.run("retry agent task", async () => {
      const task = taskId === undefined
        ? await vscode.window.showQuickPick(this.currentAgentTasks.map((item) => ({ label: item.title, item })), { title: "Retry agent task" }).then((item) => item?.item)
        : this.currentAgentTasks.find((item) => item.id === taskId);
      if (task === undefined) throw new Error("Select an agent task first");
      await this.dependencies.api.retryAgentTask(task.id);
      await this.refreshOrchestrationState();
    });
  }

  private async reassignAgentTask(taskId?: string): Promise<void> {
    await this.run("reassign agent task", async () => {
      const task = taskId === undefined
        ? await vscode.window.showQuickPick(this.currentAgentTasks.map((item) => ({ label: item.title, item })), { title: "Reassign agent task" }).then((item) => item?.item)
        : this.currentAgentTasks.find((item) => item.id === taskId);
      if (task === undefined) throw new Error("Select an agent task first");
      const agents = await this.dependencies.api.listAgents();
      const selected = await vscode.window.showQuickPick(agents.filter((agent) => agent.enabled).map((agent) => ({ label: agent.name, description: agent.role, agent })), { title: "Assign specialist" });
      if (selected === undefined) return;
      await this.dependencies.api.reassignAgentTask(task.id, selected.agent.id);
      await this.refreshOrchestrationState();
    });
  }

  private async resolveAgentConflict(): Promise<void> {
    await this.run("resolve agent conflict", async () => {
      if (this.currentOrchestration === null) throw new Error("There is no active orchestration");
      const conflicts = await this.dependencies.api.listAgentConflicts(this.currentOrchestration.id);
      const selected = await vscode.window.showQuickPick(conflicts.map((item) => ({ label: item.title, description: item.recommended_resolution, conflict: item })), { title: "Resolve agent conflict" });
      if (selected === undefined) return;
      const resolution = await vscode.window.showInputBox({ title: selected.conflict.title, value: selected.conflict.recommended_resolution });
      if (!resolution?.trim()) return;
      await this.dependencies.api.resolveAgentConflict(selected.conflict.id, resolution.trim());
      await this.refreshOrchestrationState();
    });
  }

  private async openUnifiedProposal(): Promise<void> {
    await this.run("open unified proposal", async () => {
      if (this.currentOrchestration === null) throw new Error("There is no active orchestration");
      const result = await this.dependencies.api.getUnifiedAgentResult(this.currentOrchestration.id);
      if (result === null) {
        await vscode.window.showInformationMessage("The unified result is not ready yet.");
        return;
      }
      const candidate = result.proposed_changes[0];
      if (candidate !== undefined) {
        try {
          const proposal = parseChangeProposal(JSON.stringify(candidate));
          this.dependencies.proposals.add(proposal);
          this.refreshTrees();
        } catch {
          // Agent findings remain reviewable even when no patch-shaped proposal was returned.
        }
      }
      await vscode.window.showInformationMessage(`${result.summary}\n\nRecommendations: ${result.recommendations.join("; ")}`, { modal: true });
    });
  }

  private async showAgentActivity(): Promise<void> {
    await this.run("show agent activity", async () => {
      if (this.currentOrchestration === null) throw new Error("There is no active orchestration");
      this.currentAgentEvents = await this.dependencies.api.listOrchestrationEvents(this.currentOrchestration.id);
      const lines = this.currentAgentEvents.map((event) => `${event.sequence}: ${event.event_type} ${JSON.stringify(event.data)}`);
      await vscode.window.showQuickPick(lines, { title: "Yani agent activity" });
      this.refreshAgentTrees();
    });
  }

  private async refreshOrchestrationState(): Promise<void> {
    if (this.currentOrchestration === null) return;
    this.currentOrchestration = await this.dependencies.api.getOrchestration(this.currentOrchestration.id);
    this.currentAgentTasks = await this.dependencies.api.listAgentTasks(this.currentOrchestration.id);
    this.currentAgentEvents = await this.dependencies.api.listOrchestrationEvents(this.currentOrchestration.id);
    this.refreshAgentTrees();
  }

  private async streamAgentRun(runId: string): Promise<void> {
    const operation = this.dependencies.operations.begin();
    try {
      await this.dependencies.api.streamOrchestration(runId, operation.signal, (event) => {
        this.currentAgentEvents = this.currentAgentEvents.some((item) => item.sequence === event.sequence)
          ? this.currentAgentEvents
          : [...this.currentAgentEvents, event];
        this.refreshAgentTrees();
      });
    } catch (error) {
      if (!operation.signal.aborted) {
        this.dependencies.logger.error("Agent orchestration stream failed", error, {
          operation: "orchestration.stream",
          runId,
        });
      }
    }
  }

  private refreshAgentTrees(): void {
    this.trees?.agents?.refresh();
    this.trees?.agentTasks?.refresh();
    this.trees?.agentReviews?.refresh();
    this.trees?.agentConflicts?.refresh();
    this.trees?.agentActivity?.refresh();
    this.trees?.unifiedProposal?.refresh();
  }

  private requireSignedIn(): void {
    if (this.dependencies.auth.state.status !== "signedIn") {
      throw new Error("Sign in to Yani AI first");
    }
  }

  private requireProject(): void {
    if (this.dependencies.projects.current === undefined) {
      throw new Error("Associate this workspace with a Yani AI project first");
    }
  }

  private requireTrustedWorkspace(): void {
    if (!this.dependencies.capabilities().trusted) {
      throw new Error("This action is disabled in Restricted Mode. Basic chat remains available.");
    }
  }

  private requireProposal() {
    const proposal = this.dependencies.proposals.current();
    if (proposal === undefined) {
      throw new Error("There is no proposed change to review");
    }
    return proposal;
  }

  private async requireReadPermission(mode: ContextMode): Promise<void> {
    const permission: PermissionName =
      mode === "selection" ? "readSelection" : mode === "currentFile" ? "readActiveFile" : "readWorkspace";
    await this.dependencies.permissions.require(permission, `Collect ${mode} context`);
  }

  private async run(operation: string, action: () => Promise<unknown>): Promise<void> {
    const finished = this.dependencies.logger.timed(`command.${operation}`);
    try {
      await action();
    } catch (error) {
      this.dependencies.logger.error("Command failed", error, { operation });
      await vscode.window.showErrorMessage(error instanceof Error ? error.message : "Yani AI command failed");
    } finally {
      finished();
    }
  }

  private refreshTrees(): void {
    this.trees?.project.refresh();
    this.trees?.conversations.refresh();
    this.trees?.proposals.refresh();
    this.trees?.permissions.refresh();
    this.trees?.execution?.refresh();
    this.trees?.memory?.refresh();
    this.trees?.knowledge?.refresh();
  }
}

function actionNode(label: string, command: string, icon: string): TreeNodeDefinition {
  return { label, icon, command: { command, title: label } };
}

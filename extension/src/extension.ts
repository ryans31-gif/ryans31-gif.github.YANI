import * as vscode from "vscode";

import { ApiClient } from "./api/client";
import { ChatSession } from "./application/chatSession";
import { SessionSecretStore } from "./auth/secretStore";
import { SessionManager } from "./auth/sessionManager";
import { CommandController } from "./commands/commandController";
import { VscodeContextService } from "./context/vscodeContext";
import { SafeLogger } from "./logging/logger";
import { OperationController } from "./operations/operationController";
import { PermissionManager } from "./permissions/permissionManager";
import { ProjectManager } from "./projects/projectManager";
import { ProposalApplier } from "./proposals/applier";
import { ChangeHistory } from "./proposals/history";
import { ProposalStore } from "./proposals/proposalStore";
import {
  ProposalDocumentProvider,
  proposalPreviewScheme,
  VscodeProposalPreview,
} from "./proposals/vscodePreview";
import { ChatViewProvider } from "./ui/chatView";
import { YaniStatusBar } from "./ui/statusBar";
import { YaniTreeProvider } from "./ui/treeViews";
import { detectCapabilities } from "./workspace/capabilities";
import { VscodeWorkspace } from "./workspace/vscodeWorkspace";

let activeOperations: OperationController | undefined;

export async function activate(context: vscode.ExtensionContext): Promise<void> {
  const output = vscode.window.createOutputChannel("Yani AI");
  const logger = new SafeLogger(output, () =>
    vscode.workspace.getConfiguration("yani").get<boolean>("debugLogging", false),
  );
  const secrets = new SessionSecretStore({
    get: async (key) => context.secrets.get(key),
    store: async (key, value) => context.secrets.store(key, value),
    delete: async (key) => context.secrets.delete(key),
  });
  const auth = new SessionManager(secrets);
  const api = new ApiClient({
    baseUrl: () =>
      vscode.workspace
        .getConfiguration("yani")
        .get<string>("apiBaseUrl", "http://localhost:8000/api/v1"),
    tokenProvider: auth,
  });
  auth.setApiClient(api);
  const projects = new ProjectManager(api, {
    get: (key) => context.workspaceState.get(key),
    update: async (key, value) => context.workspaceState.update(key, value),
  });
  const operationController = new OperationController();
  activeOperations = operationController;
  const proposalStore = new ProposalStore();
  const workspace = new VscodeWorkspace();
  const history = new ChangeHistory({
    get: (key, defaultValue) => context.workspaceState.get(key, defaultValue),
    update: async (key, value) => context.workspaceState.update(key, value),
  });
  const permissions = new PermissionManager(
    {
      get: (permission) =>
        vscode.workspace
          .getConfiguration("yani.permissions")
          .get<"allow" | "ask" | "deny">(permission, permission === "deleteFiles" ? "deny" : "ask"),
    },
    {
      confirm: async (permission, reason) => {
        const choice = await vscode.window.showWarningMessage(
          `Allow Yani AI permission “${permission}” for this operation?`,
          { modal: true, detail: reason },
          "Allow once",
        );
        return choice === "Allow once";
      },
    },
  );
  const capabilities = () => {
    const scheme = vscode.window.activeTextEditor?.document.uri.scheme ?? vscode.workspace.workspaceFolders?.[0]?.uri.scheme;
    return detectCapabilities({
      trusted: vscode.workspace.isTrusted,
      remoteName: vscode.env.remoteName,
      scheme,
      uiKind: vscode.env.uiKind === vscode.UIKind.Web ? "web" : "desktop",
      writable: scheme === undefined || vscode.workspace.fs.isWritableFileSystem(scheme) !== false,
    });
  };
  const applier = new ProposalApplier(
    workspace,
    history,
    permissions,
    {
      confirmDelete: async (count) =>
        (await vscode.window.showWarningMessage(
          `Separately confirm deletion of ${count} file(s).`,
          { modal: true },
          "Confirm deletion",
        )) === "Confirm deletion",
      confirmRename: async (count) =>
        (await vscode.window.showWarningMessage(
          `Separately confirm rename of ${count} file(s).`,
          { modal: true },
          "Confirm rename",
        )) === "Confirm rename",
    },
    capabilities,
  );
  const previewDocuments = new ProposalDocumentProvider();
  const preview = new VscodeProposalPreview(previewDocuments, workspace);
  const chatView = new ChatViewProvider();
  const statusBar = new YaniStatusBar();
  const contextService = new VscodeContextService(context.workspaceState);
  const chat = new ChatSession(
    api,
    projects,
    chatView,
    operationController,
    proposalStore,
    logger,
    () => vscode.workspace.getConfiguration("yani").get<boolean>("enableStreaming", true),
    () => vscode.workspace.getConfiguration("yani").get<boolean>("showModelMetadata", true),
  );
  const controller = new CommandController({
    auth,
    api,
    projects,
    chat,
    view: chatView,
    context: contextService,
    permissions,
    proposals: proposalStore,
    preview,
    proposalWorkspace: workspace,
    applier,
    history,
    operations: operationController,
    statusBar,
    logger,
    capabilities,
    clearTemporaryState: () => {
      proposalStore.clear();
      previewDocuments.clear();
    },
  });
  const projectTree = new YaniTreeProvider(() => controller.projectNodes());
  const conversationTree = new YaniTreeProvider(() => controller.conversationNodes());
  const proposalTree = new YaniTreeProvider(() => controller.proposalNodes());
  const permissionTree = new YaniTreeProvider(() => controller.permissionNodes());
  const executionTree = new YaniTreeProvider(() => controller.executionNodes());
  const memoryTree = new YaniTreeProvider(() => controller.memoryNodes());
  const knowledgeTree = new YaniTreeProvider(() => controller.knowledgeNodes());
  const agentTree = new YaniTreeProvider(() => controller.agentNodes());
  const agentTasksTree = new YaniTreeProvider(() => controller.agentTaskNodes());
  const agentReviewsTree = new YaniTreeProvider(() => controller.agentReviewNodes());
  const agentConflictsTree = new YaniTreeProvider(() => controller.agentConflictNodes());
  const agentActivityTree = new YaniTreeProvider(() => controller.agentActivityNodes());
  const unifiedProposalTree = new YaniTreeProvider(() => controller.unifiedProposalNodes());
  const pluginsTree = new YaniTreeProvider(() => controller.pluginNodes());
  controller.setTreeProviders({
    project: projectTree,
    conversations: conversationTree,
    proposals: proposalTree,
    permissions: permissionTree,
    execution: executionTree,
    memory: memoryTree,
    knowledge: knowledgeTree,
    agents: agentTree,
    agentTasks: agentTasksTree,
    agentReviews: agentReviewsTree,
    agentConflicts: agentConflictsTree,
    agentActivity: agentActivityTree,
    unifiedProposal: unifiedProposalTree,
    plugins: pluginsTree,
  });
  controller.register(context);

  context.subscriptions.push(
    output,
    statusBar,
    projectTree,
    conversationTree,
    proposalTree,
    permissionTree,
    executionTree,
    memoryTree,
    knowledgeTree,
    agentTree,
    agentTasksTree,
    agentReviewsTree,
    agentConflictsTree,
    agentActivityTree,
    unifiedProposalTree,
    pluginsTree,
    previewDocuments,
    vscode.workspace.registerTextDocumentContentProvider(proposalPreviewScheme, previewDocuments),
    vscode.window.registerWebviewViewProvider(ChatViewProvider.viewType, chatView, {
      webviewOptions: { retainContextWhenHidden: true },
    }),
    vscode.window.registerTreeDataProvider("yani.projectContext", projectTree),
    vscode.window.registerTreeDataProvider("yani.conversations", conversationTree),
    vscode.window.registerTreeDataProvider("yani.proposedChanges", proposalTree),
    vscode.window.registerTreeDataProvider("yani.permissions", permissionTree),
    vscode.window.registerTreeDataProvider("yani.execution", executionTree),
    vscode.window.registerTreeDataProvider("yani.memory", memoryTree),
    vscode.window.registerTreeDataProvider("yani.knowledge", knowledgeTree),
    vscode.window.registerTreeDataProvider("yani.agentTeam", agentTree),
    vscode.window.registerTreeDataProvider("yani.agentTasks", agentTasksTree),
    vscode.window.registerTreeDataProvider("yani.agentReviews", agentReviewsTree),
    vscode.window.registerTreeDataProvider("yani.agentConflicts", agentConflictsTree),
    vscode.window.registerTreeDataProvider("yani.agentActivity", agentActivityTree),
    vscode.window.registerTreeDataProvider("yani.unifiedProposal", unifiedProposalTree),
    vscode.window.registerTreeDataProvider("yani.plugins", pluginsTree),
    auth.onDidChange((state) => {
      void controller.authenticationChanged(state);
    }),
    projects.onDidChange(() => {
      controller.projectChanged();
    }),
    proposalStore.onDidChange(() => {
      proposalTree.refresh();
    }),
    vscode.workspace.onDidGrantWorkspaceTrust(() => {
      void chatView.setRestrictedNotice(capabilities().notice);
      projectTree.refresh();
      permissionTree.refresh();
    }),
    vscode.workspace.onDidChangeConfiguration((event) => {
      if (event.affectsConfiguration("yani")) {
        permissionTree.refresh();
      }
    }),
  );

  try {
    await controller.initialize();
  } catch (error) {
    logger.error("Extension session restoration failed", error, { operation: "activation" });
    await vscode.window.showWarningMessage(
      "Yani AI activated, but the previous backend session could not be restored. Sign in to continue.",
    );
  }
  logger.info("Extension activated", { operation: "activation" });
}

export function deactivate(): void {
  activeOperations?.stopAll();
  activeOperations = undefined;
}

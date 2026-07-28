import assert from "node:assert/strict";

import * as vscode from "vscode";

import { ApiClient } from "../../api/client";
import { assembleStream } from "../../api/sse";
import { YANI_COMMANDS } from "../../commands/commandController";
import { ContextCollector } from "../../context/collector";
import { IgnoreRules } from "../../context/ignoreRules";
import type { ChangeProposal, TokenResponse } from "../../core/types";
import { PermissionManager } from "../../permissions/permissionManager";
import { ProjectManager } from "../../projects/projectManager";
import { ProposalApplier } from "../../proposals/applier";
import { ChangeHistory } from "../../proposals/history";
import { parseChangeProposal } from "../../proposals/parser";
import { ProposalStore } from "../../proposals/proposalStore";
import {
  ProposalDocumentProvider,
  proposalPreviewScheme,
  VscodeProposalPreview,
} from "../../proposals/vscodePreview";
import { validateProposal } from "../../proposals/validator";
import { VscodeWorkspace } from "../../workspace/vscodeWorkspace";

export async function run(): Promise<void> {
  const extension = vscode.extensions.getExtension("yani-ai.yani-ai");
  assert.ok(extension, "Yani AI extension should be installed in the development host");
  await extension.activate();
  assert.equal(extension.isActive, true, "Yani AI extension should activate");
  const commands = new Set(await vscode.commands.getCommands(true));
  for (const command of YANI_COMMANDS) {
    assert.ok(commands.has(command), `${command} should be registered`);
  }
  await verifyNativeProposalWorkflow();
  if (process.env.YANI_RUN_LIVE_EXTENSION_TESTS === "1") {
    await verifyLiveBackendWorkspaceWorkflow();
  }
  await vscode.commands.executeCommand("yani.stopAllOperations");
}

async function verifyNativeProposalWorkflow(): Promise<void> {
  const workspace = new VscodeWorkspace();
  const proposal: ChangeProposal = {
    proposal_id: "integration-proposal",
    title: "Rename selected function in the test fixture",
    summary: "Exercise native preview, approval, apply, and revert.",
    rationale: "The isolated fixture makes the host-level workflow deterministic.",
    assumptions: [],
    risks: ["Test fixture only."],
    files: ["sample.ts"],
    operations: [
      {
        kind: "update",
        path: "sample.ts",
        expectedContent: "add",
        content: "sum",
        range: { start: { line: 0, character: 16 }, end: { line: 0, character: 19 } },
        reason: "Verify a selected-range workspace edit.",
      },
    ],
    expected_result: "The function name changes only after approval.",
    testing_recommendations: ["Run the extension host integration test."],
    status: "approved",
  };
  const capabilities = {
    trusted: true,
    remote: false,
    virtual: false,
    web: false,
    canModifyWorkspace: true,
  } as const;
  const validation = await validateProposal(proposal, workspace, capabilities);
  assert.equal(validation.valid, true, validation.errors.join("\n"));
  const before = await workspace.read("sample.ts");
  const documents = new ProposalDocumentProvider();
  const registration = vscode.workspace.registerTextDocumentContentProvider(
    proposalPreviewScheme,
    documents,
  );
  try {
    await new VscodeProposalPreview(documents, workspace).review(proposal);
    assert.equal(await workspace.read("sample.ts"), before, "diff preview must not modify the fixture");
  } finally {
    registration.dispose();
    documents.dispose();
  }
  const state = new Map<string, unknown>();
  const history = new ChangeHistory({
    get: <T>(key: string, fallback: T) => (state.get(key) as T | undefined) ?? fallback,
    update: async (key, value) => {
      state.set(key, value);
    },
  });
  const applier = new ProposalApplier(
    workspace,
    history,
    new PermissionManager(
      { get: () => "allow" },
      { confirm: async () => true },
    ),
    { confirmDelete: async () => true, confirmRename: async () => true },
    () => capabilities,
  );
  await applier.apply(proposal);
  assert.match(await workspace.read("sample.ts"), /function sum/u);
  await applier.revertLast();
  assert.equal(await workspace.read("sample.ts"), before);
  const realUri = workspace.uri("sample.ts").toString();
  const document = vscode.workspace.textDocuments.find((item) => item.uri.toString() === realUri);
  if (document?.isDirty) {
    await document.save();
  }
}

async function verifyLiveBackendWorkspaceWorkflow(): Promise<void> {
  const baseUrl = process.env.YANI_LIVE_API_URL ?? "http://127.0.0.1:8001/api/v1";
  const email = `milestone5-host-${Date.now()}@example.test`;
  const password = "Milestone5-test-only-password";
  const registration = await fetch(`${baseUrl}/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, display_name: "Milestone 5 Host Test", password }),
  });
  assert.equal(registration.status, 201);
  let accessToken = ((await registration.json()) as TokenResponse).access_token;
  const api = new ApiClient({
    baseUrl: () => baseUrl,
    tokenProvider: {
      getAccessToken: async () => accessToken,
      clearSession: async () => {
        accessToken = "";
      },
    },
  });
  accessToken = (await api.signIn(email, password)).access_token;
  const associationState = new Map<string, unknown>();
  const projects = new ProjectManager(api, {
    get: <T>(key: string) => associationState.get(key) as T | undefined,
    update: async (key, value) => {
      associationState.set(key, value);
    },
  });
  const project = await projects.create({
    name: "Milestone 5 Extension Host",
    description: "Disposable live Extension Development Host verification",
    technology_stack: ["TypeScript"],
    stage: "verification",
    learning_mode: false,
  });
  assert.equal(projects.current?.id, project.id);
  const conversation = await api.createConversation(project.id, "Live selected-code proposal");
  const context = new ContextCollector(new IgnoreRules([]), {
    trusted: true,
    maxFiles: 1,
    maxFileSize: 10_000,
  }).collect({
    mode: "selection",
    selection: {
      relativePath: "sample.ts",
      language: "typescript",
      content: "export function add(left: number, right: number): number {",
      selectedContent: "add",
      selection: { start: { line: 0, character: 16 }, end: { line: 0, character: 19 } },
    },
  });
  const marker = Buffer.from(
    JSON.stringify({
      task: "Document this selected function name",
      path: context.items[0]?.relativePath,
      language: context.items[0]?.language,
      selected: context.items[0]?.selectedContent,
      range: context.items[0]?.selection,
    }),
    "utf8",
  ).toString("base64");
  const events = [];
  for await (const event of api.streamChat(
    `Return a structured proposal.\n<yani_extension_proposal_request encoding="base64">${marker}</yani_extension_proposal_request>`,
    conversation.id,
  )) {
    events.push(event);
  }
  const proposal = parseChangeProposal(assembleStream(events));
  const store = new ProposalStore();
  store.add(proposal);
  const workspace = new VscodeWorkspace();
  const before = await workspace.read("sample.ts");
  store.setStatus(proposal.proposal_id, "rejected");
  assert.equal(await workspace.read("sample.ts"), before, "reject must not modify the selected file");
  const approved = store.setStatus(proposal.proposal_id, "approved");
  assert.ok(approved);
  const documents = new ProposalDocumentProvider();
  const registrationDisposable = vscode.workspace.registerTextDocumentContentProvider(
    proposalPreviewScheme,
    documents,
  );
  try {
    await new VscodeProposalPreview(documents, workspace).review(approved);
    assert.equal(await workspace.read("sample.ts"), before, "live diff preview must be non-mutating");
  } finally {
    registrationDisposable.dispose();
    documents.dispose();
  }
  const historyState = new Map<string, unknown>();
  const applier = new ProposalApplier(
    workspace,
    new ChangeHistory({
      get: <T>(key: string, fallback: T) => (historyState.get(key) as T | undefined) ?? fallback,
      update: async (key, value) => {
        historyState.set(key, value);
      },
    }),
    new PermissionManager(
      { get: () => "allow" },
      { confirm: async () => true },
    ),
    { confirmDelete: async () => true, confirmRename: async () => true },
    () => ({
      trusted: vscode.workspace.isTrusted,
      remote: false,
      virtual: false,
      web: false,
      canModifyWorkspace: true,
    }),
  );
  await applier.apply(approved);
  assert.match(await workspace.read("sample.ts"), /Yani mock proposal/u);
  await applier.revertLast();
  assert.equal(await workspace.read("sample.ts"), before);
  const realUri = workspace.uri("sample.ts").toString();
  const document = vscode.workspace.textDocuments.find((item) => item.uri.toString() === realUri);
  if (document?.isDirty) {
    await document.save();
  }
}

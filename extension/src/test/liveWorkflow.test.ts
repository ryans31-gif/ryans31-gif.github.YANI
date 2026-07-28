import { describe, expect, it } from "vitest";

import { ApiClient } from "../api/client";
import { assembleStream } from "../api/sse";
import { ContextCollector } from "../context/collector";
import { IgnoreRules } from "../context/ignoreRules";
import type { ChangeProposal, FileSnapshot, TokenResponse } from "../core/types";
import { PermissionManager } from "../permissions/permissionManager";
import { ProjectManager } from "../projects/projectManager";
import { ProposalApplier, type ProposalWorkspaceWriter } from "../proposals/applier";
import { ChangeHistory } from "../proposals/history";
import { parseChangeProposal } from "../proposals/parser";
import { ProposalStore } from "../proposals/proposalStore";
import { replaceRange, validateProposal } from "../proposals/validator";

const live = process.env.YANI_RUN_LIVE_EXTENSION_TESTS === "1" ? it : it.skip;

describe("live selection-to-approved-edit workflow", () => {
  live("uses the backend mock provider and reverts the approved change", async () => {
    const baseUrl = process.env.YANI_LIVE_API_URL ?? "http://127.0.0.1:8001/api/v1";
    const email = `milestone5-live-${Date.now()}@example.test`;
    const password = "Milestone5-test-only-password";
    const registration = await fetch(`${baseUrl}/auth/register`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, display_name: "Milestone 5 Live Test", password }),
    });
    expect(registration.status).toBe(201);
    let accessToken = ((await registration.json()) as TokenResponse).access_token;
    const client = new ApiClient({
      baseUrl: () => baseUrl,
      tokenProvider: {
        getAccessToken: async () => accessToken,
        clearSession: async () => {
          accessToken = "";
        },
      },
    });
    accessToken = (await client.signIn(email, password)).access_token;

    const state = new Map<string, unknown>();
    const projects = new ProjectManager(client, {
      get: <T>(key: string) => state.get(key) as T | undefined,
      update: async (key, value) => {
        state.set(key, value);
      },
    });
    const project = await projects.create({
      name: "Milestone 5 live workflow",
      description: "Disposable extension verification project",
      technology_stack: ["TypeScript"],
      stage: "verification",
      learning_mode: false,
    });
    expect(projects.current?.id).toBe(project.id);
    const conversation = await client.createConversation(project.id, "Selection proposal workflow");

    const bundle = new ContextCollector(new IgnoreRules([]), {
      trusted: true,
      maxFiles: 2,
      maxFileSize: 10_000,
    }).collect({
      mode: "selection",
      selection: {
        relativePath: "src/app.ts",
        language: "typescript",
        content: "const hello = true;",
        selectedContent: "hello",
        selection: { start: { line: 0, character: 6 }, end: { line: 0, character: 11 } },
      },
    });
    const marker = Buffer.from(
      JSON.stringify({
        task: "Document this selected identifier",
        path: bundle.items[0]?.relativePath,
        language: bundle.items[0]?.language,
        selected: bundle.items[0]?.selectedContent,
        range: bundle.items[0]?.selection,
      }),
      "utf8",
    ).toString("base64");
    const events = [];
    for await (const event of client.streamChat(
      `Return a structured change proposal.\n<yani_extension_proposal_request encoding="base64">${marker}</yani_extension_proposal_request>`,
      conversation.id,
    )) {
      events.push(event);
    }
    expect(events.map((event) => event.event)).toContain("complete");
    const proposal = parseChangeProposal(assembleStream(events));
    const store = new ProposalStore();
    store.add(proposal);
    const workspace = new LiveWorkspace();
    expect((await validateProposal(proposal, workspace, capabilities)).valid).toBe(true);

    store.setStatus(proposal.proposal_id, "rejected");
    expect(workspace.files.get("src/app.ts")).toBe("const hello = true;\n");
    const approved = store.setStatus(proposal.proposal_id, "approved");
    expect(approved).toBeDefined();
    const historyValues = new Map<string, unknown>();
    const history = new ChangeHistory({
      get: <T>(key: string, fallback: T) => (historyValues.get(key) as T | undefined) ?? fallback,
      update: async (key, value) => {
        historyValues.set(key, value);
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
    await applier.apply(approved as ChangeProposal);
    expect(workspace.files.get("src/app.ts")).toContain("Yani mock proposal");
    await applier.revertLast();
    expect(workspace.files.get("src/app.ts")).toBe("const hello = true;\n");
  });
});

const capabilities = {
  trusted: true,
  remote: false,
  virtual: false,
  web: false,
  canModifyWorkspace: true,
} as const;

class LiveWorkspace implements ProposalWorkspaceWriter {
  public readonly files = new Map<string, string>([["src/app.ts", "const hello = true;\n"]]);

  public async exists(path: string): Promise<boolean> {
    return this.files.has(path);
  }

  public async read(path: string): Promise<string> {
    const value = this.files.get(path);
    if (value === undefined) {
      throw new Error(`Missing ${path}`);
    }
    return value;
  }

  public isDirty(): boolean {
    return false;
  }

  public async apply(proposal: ChangeProposal): Promise<boolean> {
    for (const operation of proposal.operations) {
      if (operation.kind === "update") {
        const current = await this.read(operation.path);
        this.files.set(
          operation.path,
          operation.range === undefined
            ? operation.content
            : replaceRange(current, operation.range, operation.content),
        );
      }
    }
    return true;
  }

  public async restore(snapshots: readonly FileSnapshot[]): Promise<boolean> {
    for (const snapshot of snapshots) {
      if (snapshot.existed) {
        this.files.set(snapshot.path, snapshot.content ?? "");
      } else {
        this.files.delete(snapshot.path);
      }
    }
    return true;
  }
}

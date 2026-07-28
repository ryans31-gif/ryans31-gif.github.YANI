import { describe, expect, it, vi } from "vitest";

import type {
  ChangeProposal,
  ChangeRecord,
  FileSnapshot,
  RuntimeCapabilities,
} from "../core/types";
import { PermissionManager } from "../permissions/permissionManager";
import { ProposalApplier, type ProposalWorkspaceWriter } from "../proposals/applier";
import { ChangeHistory, type HistoryStorage } from "../proposals/history";
import { parseChangeProposal } from "../proposals/parser";
import { createDiffPreviews } from "../proposals/preview";
import { ProposalStore } from "../proposals/proposalStore";
import { validateProposal } from "../proposals/validator";

const capabilities: RuntimeCapabilities = {
  trusted: true,
  remote: false,
  virtual: false,
  web: false,
  canModifyWorkspace: true,
};

function updateProposal(overrides: Partial<ChangeProposal> = {}): ChangeProposal {
  return {
    proposal_id: "proposal-1",
    title: "Update greeting",
    summary: "Update one selected expression.",
    rationale: "Keep the change focused.",
    assumptions: [],
    risks: ["Review the output."],
    files: ["src/app.ts"],
    operations: [
      {
        kind: "update",
        path: "src/app.ts",
        expectedContent: "hello",
        content: "hello world",
        range: { start: { line: 0, character: 6 }, end: { line: 0, character: 11 } },
        reason: "Improve the greeting.",
      },
    ],
    expected_result: "Greeting is clearer.",
    testing_recommendations: ["Run tests."],
    status: "approved",
    ...overrides,
  };
}

class MemoryWorkspace implements ProposalWorkspaceWriter {
  public readonly files = new Map<string, string>([["src/app.ts", "const hello = true;\n"]]);
  public readonly dirty = new Set<string>();
  public applyCalls = 0;
  public restoreCalls = 0;

  public async exists(path: string): Promise<boolean> {
    return this.files.has(path);
  }

  public async read(path: string): Promise<string> {
    const value = this.files.get(path);
    if (value === undefined) {
      throw new Error("missing");
    }
    return value;
  }

  public isDirty(path: string): boolean {
    return this.dirty.has(path);
  }

  public async apply(proposal: ChangeProposal): Promise<boolean> {
    this.applyCalls += 1;
    for (const operation of proposal.operations) {
      if (operation.kind === "create") {
        this.files.set(operation.path, operation.content);
      } else if (operation.kind === "update") {
        this.files.set(operation.path, operation.content);
      } else if (operation.kind === "rename") {
        const content = this.files.get(operation.path) ?? "";
        this.files.delete(operation.path);
        this.files.set(operation.newPath, content);
      } else {
        this.files.delete(operation.path);
      }
    }
    return true;
  }

  public async restore(snapshots: readonly FileSnapshot[]): Promise<boolean> {
    this.restoreCalls += 1;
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

function memoryHistory(): { history: ChangeHistory; records: () => ChangeRecord[] } {
  const values = new Map<string, unknown>();
  const storage: HistoryStorage = {
    get: <T>(key: string, fallback: T) => (values.get(key) as T | undefined) ?? fallback,
    update: vi.fn(async (key, value) => {
      values.set(key, value);
    }),
  };
  const history = new ChangeHistory(storage);
  return { history, records: () => history.list() };
}

function allowPermissions(): PermissionManager {
  return new PermissionManager(
    { get: () => "allow" },
    { confirm: vi.fn(async () => true) },
  );
}

describe("structured proposal parsing", () => {
  it("parses full-content and ranged edit operations", () => {
    const proposal = updateProposal({ status: "proposed" });
    expect(parseChangeProposal(JSON.stringify(proposal))).toEqual(proposal);
  });

  it("rejects prose, missing operations, and unsupported operation kinds", () => {
    expect(() => parseChangeProposal("Here is a patch")).toThrow("valid proposal JSON");
    expect(() => parseChangeProposal(JSON.stringify({ ...updateProposal(), operations: [] }))).toThrow(
      "at least one",
    );
    expect(() =>
      parseChangeProposal(
        JSON.stringify({ ...updateProposal(), operations: [{ kind: "execute", path: "x", reason: "x" }] }),
      ),
    ).toThrow("Unsupported operation");
  });
});

describe("patch validation and diff preview", () => {
  it("rejects traversal, dirty files, malformed ranges, conflicts, and duplicates", async () => {
    const workspace = new MemoryWorkspace();
    workspace.dirty.add("src/app.ts");
    const proposal = updateProposal({
      operations: [
        ...updateProposal().operations,
        {
          kind: "create",
          path: "../outside.ts",
          content: "unsafe",
          reason: "invalid",
        },
        {
          kind: "update",
          path: "src/app.ts",
          expectedContent: "different",
          content: "replacement",
          range: { start: { line: 99, character: 0 }, end: { line: 1, character: 0 } },
          reason: "duplicate",
        },
      ],
    });
    const result = await validateProposal(proposal, workspace, capabilities);
    expect(result.valid).toBe(false);
    expect(result.errors.join(" ")).toMatch(/unsaved|workspace-relative|duplicates|malformed/u);
  });

  it("creates virtual preview content without modifying source files", async () => {
    const workspace = new MemoryWorkspace();
    const before = new Map(workspace.files);
    const previews = await createDiffPreviews(updateProposal(), workspace);
    expect(previews).toHaveLength(1);
    expect(previews[0]?.original).toBe("const hello = true;\n");
    expect(previews[0]?.proposed).toBe("const hello world = true;\n");
    expect(workspace.files).toEqual(before);
    expect(workspace.applyCalls).toBe(0);
  });

  it("disables file modifications in Restricted Mode and web hosts", async () => {
    const workspace = new MemoryWorkspace();
    const result = await validateProposal(updateProposal(), workspace, {
      ...capabilities,
      trusted: false,
      web: true,
      canModifyWorkspace: false,
    });
    expect(result.errors).toEqual(
      expect.arrayContaining([
        expect.stringContaining("Restricted Mode"),
        expect.stringContaining("does not support"),
      ]),
    );
  });
});

describe("approval-gated application and recovery", () => {
  it("does not apply rejected or merely proposed changes", async () => {
    const workspace = new MemoryWorkspace();
    const { history } = memoryHistory();
    const applier = new ProposalApplier(
      workspace,
      history,
      allowPermissions(),
      { confirmDelete: vi.fn(async () => true), confirmRename: vi.fn(async () => true) },
      () => capabilities,
    );
    await expect(applier.apply(updateProposal({ status: "rejected" }))).rejects.toThrow(
      "explicitly approved",
    );
    expect(workspace.applyCalls).toBe(0);
  });

  it("applies an approved proposal, records snapshots, and reverts it", async () => {
    const workspace = new MemoryWorkspace();
    const { history, records } = memoryHistory();
    const applier = new ProposalApplier(
      workspace,
      history,
      allowPermissions(),
      { confirmDelete: vi.fn(async () => true), confirmRename: vi.fn(async () => true) },
      () => capabilities,
    );
    await applier.apply(updateProposal());
    expect(workspace.applyCalls).toBe(1);
    expect(records()).toHaveLength(1);
    await applier.revertLast();
    expect(workspace.restoreCalls).toBe(1);
    expect(workspace.files.get("src/app.ts")).toBe("const hello = true;\n");
    expect(records()).toHaveLength(0);
  });

  it("refuses to revert over content changed after the Yani edit", async () => {
    const workspace = new MemoryWorkspace();
    const { history } = memoryHistory();
    const applier = new ProposalApplier(
      workspace,
      history,
      allowPermissions(),
      { confirmDelete: vi.fn(async () => true), confirmRename: vi.fn(async () => true) },
      () => capabilities,
    );
    await applier.apply(updateProposal());
    workspace.files.set("src/app.ts", "user changed this after apply");
    await expect(applier.revertLast()).rejects.toThrow("content changed after");
    expect(workspace.restoreCalls).toBe(0);
  });

  it("restores one file from a multi-file change record", async () => {
    const workspace = new MemoryWorkspace();
    const { history } = memoryHistory();
    const applier = new ProposalApplier(
      workspace,
      history,
      allowPermissions(),
      { confirmDelete: vi.fn(async () => true), confirmRename: vi.fn(async () => true) },
      () => capabilities,
    );
    const proposal = updateProposal({
      files: ["src/app.ts", "src/new.ts"],
      operations: [
        ...updateProposal().operations,
        { kind: "create", path: "src/new.ts", content: "new file", reason: "Add helper." },
      ],
    });
    const record = await applier.apply(proposal);
    await applier.restoreFile(record.id, "src/new.ts");
    expect(workspace.files.has("src/new.ts")).toBe(false);
    expect(history.latest()?.snapshots.map((snapshot) => snapshot.path)).toEqual(["src/app.ts"]);
  });

  it("requires separate deletion confirmation", async () => {
    const workspace = new MemoryWorkspace();
    const { history } = memoryHistory();
    const confirmDelete = vi.fn(async () => false);
    const applier = new ProposalApplier(
      workspace,
      history,
      allowPermissions(),
      { confirmDelete, confirmRename: vi.fn(async () => true) },
      () => capabilities,
    );
    const proposal = updateProposal({
      files: ["src/app.ts"],
      operations: [
        {
          kind: "delete",
          path: "src/app.ts",
          expectedContent: "const hello = true;\n",
          reason: "Remove obsolete code.",
        },
      ],
    });
    await expect(applier.apply(proposal)).rejects.toThrow("Deletion was not confirmed");
    expect(confirmDelete).toHaveBeenCalledWith(1);
    expect(workspace.applyCalls).toBe(0);
  });
});

describe("proposal decisions", () => {
  it("records approval, modification, rejection, and applied status without applying files", () => {
    const store = new ProposalStore();
    store.add(updateProposal({ status: "proposed" }));
    for (const status of ["approved", "modified", "rejected", "applied"] as const) {
      expect(store.setStatus("proposal-1", status)?.status).toBe(status);
    }
  });
});

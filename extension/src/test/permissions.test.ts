import { describe, expect, it, vi } from "vitest";

import type { PermissionBehavior, PermissionName } from "../core/types";
import { OperationController } from "../operations/operationController";
import { PermissionDeniedError, PermissionManager } from "../permissions/permissionManager";
import { detectCapabilities } from "../workspace/capabilities";

describe("permissions", () => {
  it("supports allow, ask every time, and deny", async () => {
    const prompt = { confirm: vi.fn(async () => true) };
    const behaviors = new Map<PermissionName, PermissionBehavior>([
      ["readSelection", "allow"],
      ["readWorkspace", "ask"],
      ["deleteFiles", "deny"],
    ]);
    const manager = new PermissionManager(
      { get: (permission) => behaviors.get(permission) ?? "ask" },
      prompt,
    );
    await expect(manager.require("readSelection", "read")).resolves.toBeUndefined();
    await expect(manager.require("readWorkspace", "read")).resolves.toBeUndefined();
    await expect(manager.require("deleteFiles", "delete")).rejects.toBeInstanceOf(PermissionDeniedError);
    expect(prompt.confirm).toHaveBeenCalledOnce();
  });
});

describe("Stop All Operations", () => {
  it("cancels active operations and invalidates pending generations", () => {
    const operations = new OperationController();
    const first = operations.begin();
    const second = operations.begin();
    expect(operations.activeCount).toBe(2);
    operations.stopAll();
    expect(first.signal.aborted).toBe(true);
    expect(second.signal.aborted).toBe(true);
    expect(operations.isCurrent(first.generation)).toBe(false);
    expect(operations.activeCount).toBe(0);
  });
});

describe("remote, virtual, web, and trust capabilities", () => {
  it("allows remote writable workspaces and restricts untrusted/web workspaces", () => {
    expect(
      detectCapabilities({
        trusted: true,
        remoteName: "ssh-remote",
        scheme: "vscode-remote",
        uiKind: "desktop",
        writable: true,
      }),
    ).toMatchObject({ remote: true, virtual: true, canModifyWorkspace: true });
    expect(
      detectCapabilities({
        trusted: false,
        scheme: "file",
        uiKind: "desktop",
        writable: true,
      }),
    ).toMatchObject({ trusted: false, canModifyWorkspace: false });
    expect(
      detectCapabilities({ trusted: true, scheme: "memfs", uiKind: "web", writable: true }),
    ).toMatchObject({ web: true, virtual: true, canModifyWorkspace: false });
  });
});

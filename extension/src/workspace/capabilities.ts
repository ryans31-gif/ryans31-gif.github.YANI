import type { RuntimeCapabilities } from "../core/types";

export interface WorkspaceEnvironment {
  trusted: boolean;
  remoteName?: string;
  scheme?: string;
  uiKind: "desktop" | "web";
  writable: boolean;
}

export function detectCapabilities(environment: WorkspaceEnvironment): RuntimeCapabilities {
  const remote = environment.remoteName !== undefined;
  const virtual = environment.scheme !== undefined && environment.scheme !== "file";
  const web = environment.uiKind === "web";
  if (!environment.trusted) {
    return {
      trusted: false,
      remote,
      virtual,
      web,
      canModifyWorkspace: false,
      notice: "Restricted Mode: workspace context and file changes are disabled.",
    };
  }
  const canModifyWorkspace = environment.writable && !web;
  return {
    trusted: true,
    remote,
    virtual,
    web,
    canModifyWorkspace,
    ...(canModifyWorkspace
      ? {}
      : { notice: "This workspace supports chat and context, but file changes are unavailable." }),
  };
}

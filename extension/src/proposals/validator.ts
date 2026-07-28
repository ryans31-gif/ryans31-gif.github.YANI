import type { ChangeProposal, FileOperation, RuntimeCapabilities } from "../core/types";

export interface ProposalWorkspaceReader {
  exists(path: string): Promise<boolean>;
  read(path: string): Promise<string>;
  isDirty(path: string): boolean;
}

export interface ProposalValidationResult {
  valid: boolean;
  errors: string[];
  affectedFiles: string[];
  requiresDeleteConfirmation: boolean;
  requiresRenameConfirmation: boolean;
}

export class ProposalValidationError extends Error {
  public constructor(public readonly errors: readonly string[]) {
    super(errors.join("\n"));
    this.name = "ProposalValidationError";
  }
}

export async function validateProposal(
  proposal: ChangeProposal,
  workspace: ProposalWorkspaceReader,
  capabilities: RuntimeCapabilities,
): Promise<ProposalValidationResult> {
  const errors: string[] = [];
  if (!capabilities.trusted) {
    errors.push("File changes are disabled in Restricted Mode.");
  }
  if (!capabilities.canModifyWorkspace) {
    errors.push("This workspace does not support file modifications.");
  }
  const identities = new Set<string>();
  const affectedFiles = new Set<string>();
  for (const [index, operation] of proposal.operations.entries()) {
    const label = `Operation ${index + 1}`;
    const normalized = validateRelativePath(operation.path, `${label} path`, errors);
    if (normalized === undefined) {
      continue;
    }
    if (identities.has(normalized)) {
      errors.push(`${label} duplicates an operation for ${normalized}.`);
    }
    identities.add(normalized);
    affectedFiles.add(normalized);
    if (workspace.isDirty(normalized)) {
      errors.push(`${normalized} has unsaved changes.`);
    }
    await validateOperation(operation, normalized, label, workspace, identities, affectedFiles, errors);
  }
  return {
    valid: errors.length === 0,
    errors,
    affectedFiles: [...affectedFiles],
    requiresDeleteConfirmation: proposal.operations.some((operation) => operation.kind === "delete"),
    requiresRenameConfirmation: proposal.operations.some((operation) => operation.kind === "rename"),
  };
}

async function validateOperation(
  operation: FileOperation,
  path: string,
  label: string,
  workspace: ProposalWorkspaceReader,
  identities: Set<string>,
  affectedFiles: Set<string>,
  errors: string[],
): Promise<void> {
  const exists = await workspace.exists(path);
  if (operation.kind === "create") {
    if (exists) {
      errors.push(`${label} cannot create ${path} because it already exists.`);
    }
    return;
  }
  if (!exists) {
    errors.push(`${label} requires ${path}, but the file does not exist.`);
    return;
  }
  const current = await workspace.read(path);
  const expectedCurrent =
    operation.kind === "update" && operation.range !== undefined
      ? contentInRange(current, operation.range, label, errors)
      : current;
  if (expectedCurrent !== undefined && expectedCurrent !== operation.expectedContent) {
    errors.push(`${label} conflicts with the current content of ${path}.`);
  }
  if (operation.kind !== "rename") {
    return;
  }
  const destination = validateRelativePath(operation.newPath, `${label} destination`, errors);
  if (destination === undefined) {
    return;
  }
  if (identities.has(destination)) {
    errors.push(`${label} destination duplicates another operation for ${destination}.`);
  }
  identities.add(destination);
  affectedFiles.add(destination);
  if (await workspace.exists(destination)) {
    errors.push(`${label} cannot rename to ${destination} because it already exists.`);
  }
}

function contentInRange(
  content: string,
  range: { start: { line: number; character: number }; end: { line: number; character: number } },
  label: string,
  errors: string[],
): string | undefined {
  const start = offsetAt(content, range.start.line, range.start.character);
  const end = offsetAt(content, range.end.line, range.end.character);
  if (start === undefined || end === undefined || start > end) {
    errors.push(`${label} contains a malformed or out-of-bounds range.`);
    return undefined;
  }
  return content.slice(start, end);
}

function offsetAt(content: string, line: number, character: number): number | undefined {
  if (line < 0 || character < 0 || !Number.isInteger(line) || !Number.isInteger(character)) {
    return undefined;
  }
  const lines = content.split("\n");
  const target = lines[line];
  if (target === undefined) {
    return undefined;
  }
  const normalizedTarget = target.endsWith("\r") ? target.slice(0, -1) : target;
  if (character > normalizedTarget.length) {
    return undefined;
  }
  let offset = 0;
  for (let index = 0; index < line; index += 1) {
    offset += (lines[index]?.length ?? 0) + 1;
  }
  return offset + character;
}

export function replaceRange(
  content: string,
  range: { start: { line: number; character: number }; end: { line: number; character: number } },
  replacement: string,
): string {
  const errors: string[] = [];
  const selected = contentInRange(content, range, "Update", errors);
  if (selected === undefined) {
    throw new ProposalValidationError(errors);
  }
  const start = offsetAt(content, range.start.line, range.start.character);
  const end = offsetAt(content, range.end.line, range.end.character);
  if (start === undefined || end === undefined) {
    throw new ProposalValidationError(["Update contains a malformed range."]);
  }
  return `${content.slice(0, start)}${replacement}${content.slice(end)}`;
}

export function normalizeWorkspacePath(value: string): string {
  return value.replaceAll("\\", "/").replace(/^\.\//u, "");
}

function validateRelativePath(value: string, label: string, errors: string[]): string | undefined {
  const path = normalizeWorkspacePath(value);
  if (
    !path ||
    path === "." ||
    path.startsWith("/") ||
    path.startsWith("//") ||
    /^[A-Za-z]:\//u.test(path)
  ) {
    errors.push(`${label} must be workspace-relative.`);
    return undefined;
  }
  if (path.split("/").some((segment) => segment === ".." || segment === "")) {
    errors.push(`${label} contains traversal or an empty path segment.`);
    return undefined;
  }
  return path;
}

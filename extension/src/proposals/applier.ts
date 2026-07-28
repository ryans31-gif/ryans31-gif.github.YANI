import { randomUUID } from "node:crypto";

import type { ChangeProposal, ChangeRecord, FileSnapshot, RuntimeCapabilities } from "../core/types";
import type { PermissionManager } from "../permissions/permissionManager";
import type { ChangeHistory } from "./history";
import {
  ProposalValidationError,
  type ProposalWorkspaceReader,
  validateProposal,
} from "./validator";

export interface ProposalWorkspaceWriter extends ProposalWorkspaceReader {
  apply(proposal: ChangeProposal): Promise<boolean>;
  restore(snapshots: readonly FileSnapshot[]): Promise<boolean>;
}

export interface DestructiveConfirmation {
  confirmDelete(fileCount: number): Promise<boolean>;
  confirmRename(fileCount: number): Promise<boolean>;
}

export class ProposalApplier {
  public constructor(
    private readonly workspace: ProposalWorkspaceWriter,
    private readonly history: ChangeHistory,
    private readonly permissions: PermissionManager,
    private readonly confirmation: DestructiveConfirmation,
    private readonly capabilities: () => RuntimeCapabilities,
  ) {}

  public async apply(proposal: ChangeProposal): Promise<ChangeRecord> {
    if (proposal.status !== "approved") {
      throw new ProposalValidationError(["The proposal must be explicitly approved before applying."]);
    }
    const validation = await validateProposal(proposal, this.workspace, this.capabilities());
    if (!validation.valid) {
      throw new ProposalValidationError(validation.errors);
    }
    await this.requirePermissions(proposal);
    const deleteCount = proposal.operations.filter((operation) => operation.kind === "delete").length;
    if (deleteCount > 0 && !(await this.confirmation.confirmDelete(deleteCount))) {
      throw new ProposalValidationError(["Deletion was not confirmed."]);
    }
    const renameCount = proposal.operations.filter((operation) => operation.kind === "rename").length;
    if (renameCount > 0 && !(await this.confirmation.confirmRename(renameCount))) {
      throw new ProposalValidationError(["Rename was not confirmed."]);
    }
    const snapshots = await this.snapshots(proposal);
    if (!(await this.workspace.apply(proposal))) {
      throw new Error("VS Code could not apply every approved workspace edit");
    }
    const record: ChangeRecord = {
      id: randomUUID(),
      proposalId: proposal.proposal_id,
      title: proposal.title,
      appliedAt: new Date().toISOString(),
      snapshots,
      appliedSnapshots: await this.snapshots(proposal),
    };
    await this.history.add(record);
    return record;
  }

  public async revertLast(): Promise<ChangeRecord> {
    const record = this.history.latest();
    if (record === undefined) {
      throw new Error("There is no Yani AI change to revert");
    }
    await this.permissions.require("writeWorkspace", "Revert the last Yani AI change");
    const conflicts: string[] = [];
    for (const snapshot of record.appliedSnapshots) {
      const exists = await this.workspace.exists(snapshot.path);
      if (exists !== snapshot.existed) {
        conflicts.push(`${snapshot.path} existence changed after the Yani AI edit.`);
      } else if (exists && (await this.workspace.read(snapshot.path)) !== snapshot.content) {
        conflicts.push(`${snapshot.path} content changed after the Yani AI edit.`);
      }
    }
    if (conflicts.length > 0) {
      throw new ProposalValidationError(conflicts);
    }
    if (!(await this.workspace.restore(record.snapshots))) {
      throw new Error("VS Code could not restore every file in the change record");
    }
    await this.history.remove(record.id);
    return record;
  }

  public async restoreFile(recordId: string, path: string): Promise<ChangeRecord> {
    const record = this.history.list().find((item) => item.id === recordId);
    const before = record?.snapshots.find((snapshot) => snapshot.path === path);
    const applied = record?.appliedSnapshots.find((snapshot) => snapshot.path === path);
    if (record === undefined || before === undefined || applied === undefined) {
      throw new Error("The selected file is not available in Yani AI change history");
    }
    await this.permissions.require("writeWorkspace", `Restore ${path} from Yani AI history`);
    const exists = await this.workspace.exists(path);
    if (
      exists !== applied.existed ||
      (exists && (await this.workspace.read(path)) !== applied.content)
    ) {
      throw new ProposalValidationError([`${path} changed after the Yani AI edit.`]);
    }
    if (!(await this.workspace.restore([before]))) {
      throw new Error(`VS Code could not restore ${path}`);
    }
    const remaining: ChangeRecord = {
      ...record,
      snapshots: record.snapshots.filter((snapshot) => snapshot.path !== path),
      appliedSnapshots: record.appliedSnapshots.filter((snapshot) => snapshot.path !== path),
    };
    if (remaining.snapshots.length === 0) {
      await this.history.remove(record.id);
    } else {
      await this.history.replace(remaining);
    }
    return record;
  }

  private async snapshots(proposal: ChangeProposal): Promise<FileSnapshot[]> {
    const paths = new Set<string>();
    for (const operation of proposal.operations) {
      paths.add(operation.path);
      if (operation.kind === "rename") {
        paths.add(operation.newPath);
      }
    }
    const snapshots: FileSnapshot[] = [];
    for (const path of paths) {
      const existed = await this.workspace.exists(path);
      snapshots.push({
        path,
        existed,
        ...(existed ? { content: await this.workspace.read(path) } : {}),
      });
    }
    return snapshots;
  }

  private async requirePermissions(proposal: ChangeProposal): Promise<void> {
    if (proposal.operations.some((operation) => operation.kind === "update")) {
      await this.permissions.require("writeWorkspace", "Apply approved updates");
    }
    if (proposal.operations.some((operation) => operation.kind === "create")) {
      await this.permissions.require("createFiles", "Create approved files");
    }
    if (proposal.operations.some((operation) => operation.kind === "rename")) {
      await this.permissions.require("renameFiles", "Rename approved files");
    }
    if (proposal.operations.some((operation) => operation.kind === "delete")) {
      await this.permissions.require("deleteFiles", "Delete approved files");
    }
  }
}

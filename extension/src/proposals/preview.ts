import type { ChangeProposal } from "../core/types";
import type { ProposalWorkspaceReader } from "./validator";
import { replaceRange } from "./validator";

export interface DiffPreview {
  label: string;
  path: string;
  original: string;
  proposed: string;
  reason: string;
  destructive: boolean;
}

export async function createDiffPreviews(
  proposal: ChangeProposal,
  workspace: ProposalWorkspaceReader,
): Promise<DiffPreview[]> {
  const previews: DiffPreview[] = [];
  for (const operation of proposal.operations) {
    switch (operation.kind) {
      case "create":
        previews.push({
          label: `Create ${operation.path}`,
          path: operation.path,
          original: "",
          proposed: operation.content,
          reason: operation.reason,
          destructive: false,
        });
        break;
      case "update":
        {
        const original = await workspace.read(operation.path);
        previews.push({
          label: `Update ${operation.path}`,
          path: operation.path,
          original,
          proposed:
            operation.range === undefined
              ? operation.content
              : replaceRange(original, operation.range, operation.content),
          reason: operation.reason,
          destructive: false,
        });
        break;
        }
      case "rename":
        previews.push({
          label: `Rename ${operation.path} → ${operation.newPath}`,
          path: operation.newPath,
          original: await workspace.read(operation.path),
          proposed: await workspace.read(operation.path),
          reason: operation.reason,
          destructive: true,
        });
        break;
      case "delete":
        previews.push({
          label: `Delete ${operation.path}`,
          path: operation.path,
          original: await workspace.read(operation.path),
          proposed: "",
          reason: operation.reason,
          destructive: true,
        });
        break;
    }
  }
  return previews;
}

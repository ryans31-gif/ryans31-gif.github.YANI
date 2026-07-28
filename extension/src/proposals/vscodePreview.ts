import * as vscode from "vscode";

import type { ChangeProposal } from "../core/types";
import { createDiffPreviews } from "./preview";
import type { ProposalWorkspaceReader } from "./validator";

const PREVIEW_SCHEME = "yani-proposal";

export class ProposalDocumentProvider implements vscode.TextDocumentContentProvider {
  private readonly documents = new Map<string, string>();
  private readonly changeEmitter = new vscode.EventEmitter<vscode.Uri>();

  public readonly onDidChange = this.changeEmitter.event;

  public provideTextDocumentContent(uri: vscode.Uri): string {
    return this.documents.get(uri.toString()) ?? "";
  }

  public set(id: string, side: "original" | "proposed", path: string, content: string): vscode.Uri {
    const uri = vscode.Uri.from({
      scheme: PREVIEW_SCHEME,
      authority: side,
      path: `/${encodeURIComponent(id)}/${path}`,
    });
    this.documents.set(uri.toString(), content);
    this.changeEmitter.fire(uri);
    return uri;
  }

  public clear(): void {
    this.documents.clear();
  }

  public dispose(): void {
    this.documents.clear();
    this.changeEmitter.dispose();
  }
}

export class VscodeProposalPreview {
  public constructor(
    private readonly documents: ProposalDocumentProvider,
    private readonly workspace: ProposalWorkspaceReader,
  ) {}

  public async review(proposal: ChangeProposal): Promise<void> {
    const previews = await createDiffPreviews(proposal, this.workspace);
    if (previews.length === 0) {
      throw new Error("The proposal contains no file previews");
    }
    for (const [index, preview] of previews.entries()) {
      const original = this.documents.set(
        `${proposal.proposal_id}-${index}`,
        "original",
        preview.path,
        preview.original,
      );
      const proposed = this.documents.set(
        `${proposal.proposal_id}-${index}`,
        "proposed",
        preview.path,
        preview.proposed,
      );
      await vscode.commands.executeCommand(
        "vscode.diff",
        original,
        proposed,
        `Yani AI: ${preview.label} — ${preview.reason}`,
        { preview: true },
      );
    }
  }
}

export const proposalPreviewScheme = PREVIEW_SCHEME;

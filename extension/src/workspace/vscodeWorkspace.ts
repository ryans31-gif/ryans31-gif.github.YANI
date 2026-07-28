import * as vscode from "vscode";

import type { ChangeProposal, FileSnapshot } from "../core/types";
import type { ProposalWorkspaceWriter } from "../proposals/applier";
import { normalizeWorkspacePath } from "../proposals/validator";

export class VscodeWorkspace implements ProposalWorkspaceWriter {
  public async exists(path: string): Promise<boolean> {
    try {
      await vscode.workspace.fs.stat(this.uri(path));
      return true;
    } catch (error) {
      if (error instanceof vscode.FileSystemError && error.code === "FileNotFound") {
        return false;
      }
      throw error;
    }
  }

  public async read(path: string): Promise<string> {
    const uri = this.uri(path);
    const openDocument = vscode.workspace.textDocuments.find(
      (document) => document.uri.toString() === uri.toString(),
    );
    return openDocument?.getText() ?? new TextDecoder().decode(await vscode.workspace.fs.readFile(uri));
  }

  public isDirty(path: string): boolean {
    const target = this.uri(path).toString();
    return vscode.workspace.textDocuments.some(
      (document) => document.uri.toString() === target && document.isDirty,
    );
  }

  public async apply(proposal: ChangeProposal): Promise<boolean> {
    const edit = new vscode.WorkspaceEdit();
    for (const operation of proposal.operations) {
      const source = this.uri(operation.path);
      switch (operation.kind) {
        case "create":
          edit.createFile(source, { ignoreIfExists: false });
          edit.insert(source, new vscode.Position(0, 0), operation.content);
          break;
        case "update": {
          const document = await vscode.workspace.openTextDocument(source);
          const range =
            operation.range === undefined
              ? fullRange(document)
              : new vscode.Range(
                  new vscode.Position(operation.range.start.line, operation.range.start.character),
                  new vscode.Position(operation.range.end.line, operation.range.end.character),
                );
          edit.replace(source, range, operation.content);
          break;
        }
        case "rename":
          edit.renameFile(source, this.uri(operation.newPath), {
            overwrite: false,
            ignoreIfExists: false,
          });
          break;
        case "delete":
          edit.deleteFile(source, { recursive: false, ignoreIfNotExists: false });
          break;
      }
    }
    return vscode.workspace.applyEdit(edit, { isRefactoring: true });
  }

  public async restore(snapshots: readonly FileSnapshot[]): Promise<boolean> {
    const edit = new vscode.WorkspaceEdit();
    for (const snapshot of snapshots) {
      const uri = this.uri(snapshot.path);
      const exists = await this.exists(snapshot.path);
      if (!snapshot.existed) {
        if (exists) {
          edit.deleteFile(uri, { recursive: false, ignoreIfNotExists: false });
        }
        continue;
      }
      const content = snapshot.content ?? "";
      if (!exists) {
        edit.createFile(uri, { ignoreIfExists: false });
        edit.insert(uri, new vscode.Position(0, 0), content);
      } else {
        const document = await vscode.workspace.openTextDocument(uri);
        edit.replace(uri, fullRange(document), content);
      }
    }
    return vscode.workspace.applyEdit(edit, { isRefactoring: true });
  }

  public uri(path: string): vscode.Uri {
    const root = activeWorkspaceRoot();
    return vscode.Uri.joinPath(root, ...normalizeWorkspacePath(path).split("/"));
  }
}

export function activeWorkspaceRoot(): vscode.Uri {
  const active = vscode.window.activeTextEditor?.document.uri;
  const folder = active === undefined ? undefined : vscode.workspace.getWorkspaceFolder(active);
  const root = folder?.uri ?? vscode.workspace.workspaceFolders?.[0]?.uri;
  if (root === undefined) {
    throw new Error("Open a workspace folder before reviewing file changes");
  }
  return root;
}

function fullRange(document: vscode.TextDocument): vscode.Range {
  return new vscode.Range(new vscode.Position(0, 0), document.positionAt(document.getText().length));
}

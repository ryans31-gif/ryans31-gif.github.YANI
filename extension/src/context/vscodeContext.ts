import * as vscode from "vscode";

import type { ContextBundle, ContextMode } from "../core/types";
import { ContextCollector, type ContextCandidate } from "./collector";
import { IgnoreRules, type IgnoreSource } from "./ignoreRules";

const CUSTOM_CONTEXT_KEY = "yani.customContextFiles";

export class VscodeContextService {
  public constructor(private readonly state: vscode.Memento) {}

  public async collect(mode: ContextMode): Promise<ContextBundle> {
    const configuration = vscode.workspace.getConfiguration("yani");
    const root = activeRoot();
    const ignores = new IgnoreRules(await ignoreSources(root, configuration));
    const collector = new ContextCollector(ignores, {
      trusted: vscode.workspace.isTrusted,
      maxFiles: configuration.get<number>("maxContextFiles", 10),
      maxFileSize: configuration.get<number>("maxFileSize", 100_000),
    });
    const editor = vscode.window.activeTextEditor;
    const currentFile = editor === undefined ? undefined : candidateFromDocument(editor.document);
    const selection = editor === undefined ? undefined : candidateFromSelection(editor);
    const candidates =
      mode === "relevant" || mode === "custom"
        ? await relevantCandidates(
            root,
            configuration.get<number>("maxContextFiles", 10) * 4,
            configuration.get<number>("maxFileSize", 100_000),
          )
        : undefined;
    return collector.collect({
      mode,
      selection,
      currentFile,
      candidates,
      customPaths: new Set(this.state.get<string[]>(CUSTOM_CONTEXT_KEY, [])),
    });
  }

  public async confirm(bundle: ContextBundle): Promise<boolean> {
    if (!vscode.workspace.isTrusted || bundle.items.length === 0) {
      return bundle.items.length === 0;
    }
    const configuration = vscode.workspace.getConfiguration("yani");
    if (!configuration.get<boolean>("confirmBeforeSendingCode", true)) {
      return true;
    }
    const detail = [
      `Mode: ${bundle.summary.mode}`,
      `Included: ${bundle.summary.includedFiles.join(", ") || "none"}`,
      `Excluded: ${bundle.summary.excludedFiles.join(", ") || "none"}`,
      `Approximate size: ${bundle.summary.approximateCharacters.toLocaleString()} characters`,
      `Sensitive items: ${bundle.summary.detectedSensitiveItems.join(", ") || "none"}`,
    ].join("\n");
    const choice = await vscode.window.showInformationMessage(
      "Review the workspace context before sending code to Yani AI.",
      { modal: true, detail },
      "Send approved context",
    );
    return choice === "Send approved context";
  }

  public async add(uri: vscode.Uri): Promise<void> {
    const path = vscode.workspace.asRelativePath(uri, false).replaceAll("\\", "/");
    const current = new Set(this.state.get<string[]>(CUSTOM_CONTEXT_KEY, []));
    current.add(path);
    await this.state.update(CUSTOM_CONTEXT_KEY, [...current].sort());
  }

  public async remove(uri: vscode.Uri): Promise<void> {
    const path = vscode.workspace.asRelativePath(uri, false).replaceAll("\\", "/");
    const current = new Set(this.state.get<string[]>(CUSTOM_CONTEXT_KEY, []));
    current.delete(path);
    await this.state.update(CUSTOM_CONTEXT_KEY, [...current].sort());
  }

  public customPaths(): string[] {
    return this.state.get<string[]>(CUSTOM_CONTEXT_KEY, []);
  }
}

function activeRoot(): vscode.Uri {
  const activeUri = vscode.window.activeTextEditor?.document.uri;
  const root =
    (activeUri === undefined ? undefined : vscode.workspace.getWorkspaceFolder(activeUri)?.uri) ??
    vscode.workspace.workspaceFolders?.[0]?.uri;
  if (root === undefined) {
    throw new Error("Open a workspace folder before collecting project context");
  }
  return root;
}

function candidateFromDocument(document: vscode.TextDocument): ContextCandidate {
  return {
    relativePath: vscode.workspace.asRelativePath(document.uri, false).replaceAll("\\", "/"),
    language: document.languageId,
    content: document.getText(),
    diagnostics: diagnosticsFor(document.uri),
  };
}

function candidateFromSelection(editor: vscode.TextEditor): ContextCandidate | undefined {
  if (editor.selection.isEmpty) {
    return undefined;
  }
  const document = editor.document;
  const firstLine = Math.max(0, editor.selection.start.line - 3);
  const lastLine = Math.min(document.lineCount - 1, editor.selection.end.line + 3);
  const nearby = new vscode.Range(firstLine, 0, lastLine, document.lineAt(lastLine).text.length);
  return {
    relativePath: vscode.workspace.asRelativePath(document.uri, false).replaceAll("\\", "/"),
    language: document.languageId,
    content: document.getText(nearby),
    selectedContent: document.getText(editor.selection),
    selection: {
      start: {
        line: editor.selection.start.line,
        character: editor.selection.start.character,
      },
      end: {
        line: editor.selection.end.line,
        character: editor.selection.end.character,
      },
    },
    diagnostics: vscode.languages
      .getDiagnostics(document.uri)
      .filter((diagnostic) => diagnostic.range.intersection(nearby) !== undefined)
      .map(formatDiagnostic),
  };
}

async function relevantCandidates(
  root: vscode.Uri,
  limit: number,
  maxFileSize: number,
): Promise<ContextCandidate[]> {
  const pattern = new vscode.RelativePattern(root, "**/*");
  const uris = await vscode.workspace.findFiles(
    pattern,
    "**/{.git,node_modules,.venv,venv,dist,build,coverage}/**",
    limit,
  );
  const candidates: ContextCandidate[] = [];
  for (const uri of uris) {
    const stat = await vscode.workspace.fs.stat(uri);
    if (stat.type !== vscode.FileType.File || stat.size > maxFileSize) {
      continue;
    }
    const content = new TextDecoder().decode(await vscode.workspace.fs.readFile(uri));
    candidates.push({
      relativePath: vscode.workspace.asRelativePath(uri, false).replaceAll("\\", "/"),
      language: languageFromPath(uri.path),
      content,
      diagnostics: diagnosticsFor(uri),
    });
  }
  return candidates;
}

async function ignoreSources(
  root: vscode.Uri,
  configuration: vscode.WorkspaceConfiguration,
): Promise<IgnoreSource[]> {
  const sources: IgnoreSource[] = [];
  for (const name of [".gitignore", ".yaniignore"] as const) {
    try {
      const content = new TextDecoder().decode(await vscode.workspace.fs.readFile(vscode.Uri.joinPath(root, name)));
      sources.push({ name, content });
    } catch (error) {
      if (!(error instanceof vscode.FileSystemError && error.code === "FileNotFound")) {
        throw error;
      }
    }
  }
  sources.push({ name: "user", content: configuration.get<string[]>("exclusions", []).join("\n") });
  return sources;
}

function diagnosticsFor(uri: vscode.Uri): string[] {
  return vscode.languages.getDiagnostics(uri).map(formatDiagnostic);
}

function formatDiagnostic(diagnostic: vscode.Diagnostic): string {
  const source = diagnostic.source ?? "compiler";
  const severity = vscode.DiagnosticSeverity[diagnostic.severity] ?? "Information";
  return `${source} ${severity} at ${diagnostic.range.start.line + 1}:${diagnostic.range.start.character + 1}: ${diagnostic.message}`;
}

function languageFromPath(path: string): string {
  const suffix = path.slice(path.lastIndexOf(".") + 1).toLowerCase();
  const aliases: Readonly<Record<string, string>> = {
    js: "javascript",
    jsx: "javascriptreact",
    py: "python",
    ts: "typescript",
    tsx: "typescriptreact",
  };
  return aliases[suffix] ?? (suffix || "text");
}

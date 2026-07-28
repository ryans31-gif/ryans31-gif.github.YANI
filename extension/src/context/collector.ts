import type { ContextBundle, ContextItem, ContextMode, TextRange } from "../core/types";
import type { IgnoreRules } from "./ignoreRules";
import { redactSecrets } from "./secretScanner";

export interface ContextCandidate {
  relativePath: string;
  language: string;
  content: string;
  diagnostics?: readonly string[];
  selectedContent?: string;
  selection?: TextRange;
}

export interface CollectContextRequest {
  mode: ContextMode;
  selection?: ContextCandidate;
  currentFile?: ContextCandidate;
  candidates?: readonly ContextCandidate[];
  customPaths?: ReadonlySet<string>;
}

export interface ContextCollectorOptions {
  maxFiles: number;
  maxFileSize: number;
  trusted: boolean;
}

export class ContextCollector {
  public constructor(
    private readonly ignores: IgnoreRules,
    private readonly options: ContextCollectorOptions,
  ) {}

  public collect(request: CollectContextRequest): ContextBundle {
    if (!this.options.trusted) {
      return emptyBundle(request.mode, "Workspace context disabled in Restricted Mode");
    }
    const candidates = this.selectCandidates(request);
    const included: ContextItem[] = [];
    const excludedFiles: string[] = [];
    const sensitiveKinds = new Set<string>();
    for (const candidate of candidates) {
      if (included.length >= this.options.maxFiles) {
        excludedFiles.push(`${candidate.relativePath} (file limit)`);
        continue;
      }
      if (this.ignores.isIgnored(candidate.relativePath)) {
        excludedFiles.push(`${candidate.relativePath} (ignored)`);
        continue;
      }
      if (Buffer.byteLength(candidate.content, "utf8") > this.options.maxFileSize) {
        excludedFiles.push(`${candidate.relativePath} (too large)`);
        continue;
      }
      if (candidate.content.includes("\u0000")) {
        excludedFiles.push(`${candidate.relativePath} (binary content)`);
        continue;
      }
      const redacted = redactSecrets(candidate.content);
      for (const finding of redacted.findings) {
        sensitiveKinds.add(`${candidate.relativePath}: ${finding.kind} redacted`);
      }
      included.push({
        relativePath: candidate.relativePath,
        language: candidate.language,
        content: redacted.content,
        diagnostics: [...(candidate.diagnostics ?? [])],
        redactionCount: redacted.findings.length,
        ...(candidate.selectedContent === undefined
          ? {}
          : { selectedContent: redactSecrets(candidate.selectedContent).content }),
        ...(candidate.selection === undefined ? {} : { selection: candidate.selection }),
      });
    }
    return {
      items: included,
      summary: {
        mode: request.mode,
        includedFiles: included.map((item) => item.relativePath),
        excludedFiles,
        approximateCharacters: included.reduce((total, item) => total + item.content.length, 0),
        detectedSensitiveItems: [...sensitiveKinds],
      },
    };
  }

  private selectCandidates(request: CollectContextRequest): readonly ContextCandidate[] {
    if (request.mode === "selection") {
      return request.selection === undefined ? [] : [request.selection];
    }
    if (request.mode === "currentFile") {
      return request.currentFile === undefined ? [] : [request.currentFile];
    }
    const candidates = request.candidates ?? [];
    if (request.mode === "custom") {
      return candidates.filter((candidate) => request.customPaths?.has(candidate.relativePath) ?? false);
    }
    return candidates;
  }
}

function emptyBundle(mode: ContextMode, reason: string): ContextBundle {
  return {
    items: [],
    summary: {
      mode,
      includedFiles: [],
      excludedFiles: [reason],
      approximateCharacters: 0,
      detectedSensitiveItems: [],
    },
  };
}

export function formatContextForPrompt(bundle: ContextBundle, question: string): string {
  const blocks = bundle.items.map((item) => {
    const diagnostics =
      item.diagnostics.length === 0 ? "" : `\nDiagnostics:\n${item.diagnostics.join("\n")}`;
    const selection =
      item.selection === undefined
        ? ""
        : `\nSelected range: ${item.selection.start.line}:${item.selection.start.character}-${item.selection.end.line}:${item.selection.end.character}`;
    return `File: ${item.relativePath}\nLanguage: ${item.language}${selection}${diagnostics}\n\`\`\`${item.language}\n${item.content}\n\`\`\``;
  });
  return `${question.trim()}\n\nApproved workspace context (${bundle.summary.mode}):\n${blocks.join("\n\n")}`;
}

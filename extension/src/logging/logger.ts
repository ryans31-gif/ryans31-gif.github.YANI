import type * as vscode from "vscode";

const SENSITIVE_FIELD = /token|password|secret|api.?key|authorization/iu;

export interface OperationLog {
  operation?: string;
  requestId?: string;
  fileCount?: number;
  proposalId?: string;
  durationMilliseconds?: number;
  error?: string;
  [key: string]: unknown;
}

export class SafeLogger {
  public constructor(
    private readonly channel: vscode.OutputChannel,
    private readonly debugEnabled: () => boolean,
  ) {}

  public info(message: string, fields: OperationLog): void {
    this.write("INFO", message, fields);
  }

  public error(message: string, error: unknown, fields: Omit<OperationLog, "error">): void {
    const safeError = error instanceof Error ? error.message : "Unknown error";
    this.write("ERROR", message, { ...fields, error: redactMessage(safeError) });
  }

  public debug(message: string, fields: OperationLog): void {
    if (this.debugEnabled()) {
      this.write("DEBUG", message, fields);
    }
  }

  public timed(operation: string, fields: Omit<OperationLog, "operation"> = {}): () => void {
    const started = Date.now();
    this.info("Operation started", { operation, ...fields });
    return () => {
      this.info("Operation completed", {
        operation,
        ...fields,
        durationMilliseconds: Date.now() - started,
      });
    };
  }

  private write(level: string, message: string, fields: OperationLog): void {
    const safeFields = Object.fromEntries(
      Object.entries(fields)
        .filter(([key, value]) => value !== undefined && !SENSITIVE_FIELD.test(key))
        .map(([key, value]) => [key, typeof value === "string" ? redactMessage(value) : value]),
    );
    this.channel.appendLine(
      `${new Date().toISOString()} ${level} ${redactMessage(message)} ${JSON.stringify(safeFields)}`,
    );
  }
}

function redactMessage(value: string): string {
  return value
    .replace(/Bearer\s+\S+/giu, "Bearer [REDACTED]")
    .replace(/\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b/gu, "[REDACTED_TOKEN]")
    .replace(/\b(?:api.?key|password|secret|token)\s*[:=]\s*\S+/giu, "$1=[REDACTED]");
}

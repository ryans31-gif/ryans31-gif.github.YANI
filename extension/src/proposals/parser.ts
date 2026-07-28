import type { ChangeProposal, FileOperation, ProposalStatus } from "../core/types";

export class ProposalParseError extends Error {
  public constructor(message: string) {
    super(message);
    this.name = "ProposalParseError";
  }
}

export function parseChangeProposal(value: string): ChangeProposal {
  const normalized = value
    .trim()
    .replace(/^```(?:json)?\s*/iu, "")
    .replace(/\s*```$/u, "");
  let parsed: unknown;
  try {
    parsed = JSON.parse(normalized);
  } catch {
    throw new ProposalParseError("The model response was not valid proposal JSON");
  }
  if (!isRecord(parsed)) {
    throw new ProposalParseError("The proposal must be a JSON object");
  }
  const proposalId = requiredString(parsed, "proposal_id");
  const status = requiredString(parsed, "status");
  if (!isProposalStatus(status)) {
    throw new ProposalParseError(`Unsupported proposal status: ${status}`);
  }
  const operationsValue = parsed.operations;
  if (!Array.isArray(operationsValue) || operationsValue.length === 0) {
    throw new ProposalParseError("The proposal requires at least one edit operation");
  }
  const operations = operationsValue.map(parseOperation);
  const files = requiredStrings(parsed, "files");
  return {
    proposal_id: proposalId,
    title: requiredString(parsed, "title"),
    summary: requiredString(parsed, "summary"),
    rationale: requiredString(parsed, "rationale"),
    assumptions: requiredStrings(parsed, "assumptions"),
    risks: requiredStrings(parsed, "risks"),
    files,
    operations,
    expected_result: requiredString(parsed, "expected_result"),
    testing_recommendations: requiredStrings(parsed, "testing_recommendations"),
    status,
  };
}

function parseOperation(value: unknown, index: number): FileOperation {
  if (!isRecord(value)) {
    throw new ProposalParseError(`Operation ${index + 1} must be an object`);
  }
  const kind = requiredString(value, "kind");
  const path = requiredString(value, "path");
  const reason = requiredString(value, "reason");
  switch (kind) {
    case "create":
      return { kind, path, reason, content: stringValue(value, "content") };
    case "update":
      return {
        kind,
        path,
        reason,
        expectedContent: stringValue(value, "expectedContent"),
        content: stringValue(value, "content"),
        ...(value.range === undefined ? {} : { range: parseRange(value.range) }),
      };
    case "rename":
      return {
        kind,
        path,
        reason,
        newPath: requiredString(value, "newPath"),
        expectedContent: stringValue(value, "expectedContent"),
      };
    case "delete":
      return {
        kind,
        path,
        reason,
        expectedContent: stringValue(value, "expectedContent"),
      };
    default:
      throw new ProposalParseError(`Unsupported operation kind: ${kind}`);
  }
}

function parseRange(value: unknown): { start: { line: number; character: number }; end: { line: number; character: number } } {
  if (!isRecord(value) || !isRecord(value.start) || !isRecord(value.end)) {
    throw new ProposalParseError("range must contain start and end positions");
  }
  return { start: parsePosition(value.start), end: parsePosition(value.end) };
}

function parsePosition(value: Readonly<Record<string, unknown>>): { line: number; character: number } {
  if (
    typeof value.line !== "number" ||
    !Number.isInteger(value.line) ||
    typeof value.character !== "number" ||
    !Number.isInteger(value.character)
  ) {
    throw new ProposalParseError("range positions must use integer line and character values");
  }
  return { line: value.line, character: value.character };
}

function requiredString(value: Readonly<Record<string, unknown>>, key: string): string {
  const field = value[key];
  if (typeof field !== "string" || !field.trim()) {
    throw new ProposalParseError(`${key} must be a non-empty string`);
  }
  return field;
}

function stringValue(value: Readonly<Record<string, unknown>>, key: string): string {
  const field = value[key];
  if (typeof field !== "string") {
    throw new ProposalParseError(`${key} must be a string`);
  }
  return field;
}

function requiredStrings(value: Readonly<Record<string, unknown>>, key: string): string[] {
  const field = value[key];
  if (!Array.isArray(field) || !field.every((item) => typeof item === "string")) {
    throw new ProposalParseError(`${key} must be a string array`);
  }
  return field;
}

function isProposalStatus(value: string): value is ProposalStatus {
  return ["proposed", "approved", "modified", "rejected", "applied", "failed"].includes(value);
}

function isRecord(value: unknown): value is Readonly<Record<string, unknown>> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

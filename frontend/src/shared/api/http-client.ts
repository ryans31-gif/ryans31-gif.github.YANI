import { env } from "@/shared/config/env";
import type { ProblemDetail, StreamEvent } from "@/shared/types/api";

interface RequestOptions extends Omit<RequestInit, "body"> {
  body?: unknown;
  timeoutMs?: number;
}

let accessToken: string | null = null;
let unauthorizedHandler: (() => void) | null = null;

export class ApiError extends Error {
  readonly status: number;
  readonly code: string | undefined;

  constructor(status: number, message: string, code?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

export function setApiAccessToken(token: string | null): void {
  accessToken = token;
}

export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

export function buildApiUrl(path: string): string {
  let normalizedPath = path.startsWith("/") ? path : `/${path}`;
  // Feature clients historically used both `/resource` and `/api/v1/resource`.
  // Keep both forms safe when the configured base already contains the API prefix.
  if (env.apiBaseUrl.endsWith("/api/v1") && normalizedPath.startsWith("/api/v1/")) {
    normalizedPath = normalizedPath.slice("/api/v1".length);
  }
  return `${env.apiBaseUrl}${normalizedPath}`;
}

async function safeError(response: Response): Promise<ApiError> {
  let problem: ProblemDetail = {};
  try {
    problem = (await response.json()) as ProblemDetail;
  } catch {
    // A non-JSON reverse-proxy response is represented by the safe fallback below.
  }
  const fallback =
    response.status === 401
      ? "Your session has expired. Please sign in again."
      : response.status >= 500
        ? "The Yani service is temporarily unavailable."
        : `Request failed (${response.status}).`;
  return new ApiError(response.status, problem.detail ?? fallback, problem.code);
}

function composeSignal(signal: AbortSignal | null | undefined, timeoutMs: number): AbortSignal {
  const timeoutSignal = AbortSignal.timeout(timeoutMs);
  return signal ? AbortSignal.any([signal, timeoutSignal]) : timeoutSignal;
}

export async function apiRequest<ResponseBody>(
  path: string,
  options: RequestOptions = {},
): Promise<ResponseBody> {
  const { body, headers, timeoutMs = 20_000, ...request } = options;
  const requestHeaders = new Headers(headers);
  requestHeaders.set("Accept", "application/json");
  if (accessToken) requestHeaders.set("Authorization", `Bearer ${accessToken}`);
  if (body !== undefined && !(body instanceof URLSearchParams)) {
    requestHeaders.set("Content-Type", "application/json");
  }
  let response: Response;
  try {
    response = await fetch(buildApiUrl(path), {
      ...request,
      body:
        body === undefined
          ? undefined
          : body instanceof URLSearchParams
            ? body
            : JSON.stringify(body),
      headers: requestHeaders,
      signal: composeSignal(options.signal, timeoutMs),
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError(0, "Unable to reach the Yani service.");
  }
  if (!response.ok) {
    const error = await safeError(response);
    if (response.status === 401) unauthorizedHandler?.();
    throw error;
  }
  if (response.status === 204) return undefined as ResponseBody;
  return (await response.json()) as ResponseBody;
}

export function getJson<ResponseBody>(path: string, options: RequestOptions = {}) {
  return apiRequest<ResponseBody>(path, { ...options, method: "GET" });
}

export async function streamJsonEvents(
  path: string,
  body: unknown,
  signal: AbortSignal,
  onEvent: (event: StreamEvent) => void,
): Promise<void> {
  const headers = new Headers({ Accept: "text/event-stream", "Content-Type": "application/json" });
  if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
  const response = await fetch(buildApiUrl(path), {
    method: "POST",
    body: JSON.stringify(body),
    headers,
    signal,
  });
  if (!response.ok) {
    const error = await safeError(response);
    if (response.status === 401) unauthorizedHandler?.();
    throw error;
  }
  if (!response.body) throw new ApiError(502, "The model did not provide a response stream.");

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    buffer += decoder.decode(value, { stream: !done });
    const frames = buffer.split("\n\n");
    buffer = frames.pop() ?? "";
    for (const frame of frames) {
      const eventLine = frame.split("\n").find((line) => line.startsWith("event:"));
      const dataLine = frame.split("\n").find((line) => line.startsWith("data:"));
      if (!eventLine || !dataLine) continue;
      const event = eventLine.slice(6).trim();
      if (!["start", "token", "complete", "error"].includes(event)) continue;
      const data = JSON.parse(dataLine.slice(5).trim()) as Record<string, unknown>;
      onEvent({ event: event as StreamEvent["event"], data });
    }
    if (done) break;
  }
}

export async function streamServerEvents(
  path: string,
  signal: AbortSignal,
  onEvent: (event: string, data: Record<string, unknown>) => void,
): Promise<void> {
  const headers = new Headers({ Accept: "text/event-stream" });
  if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
  const response = await fetch(buildApiUrl(path), { headers, signal });
  if (!response.ok) {
    const error = await safeError(response);
    if (response.status === 401) unauthorizedHandler?.();
    throw error;
  }
  if (!response.body) throw new ApiError(502, "The execution service did not provide output.");
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    buffer += decoder.decode(value, { stream: !done });
    const frames = buffer.split("\n\n");
    buffer = frames.pop() ?? "";
    for (const frame of frames) {
      const lines = frame.split("\n");
      const event = lines.find((line) => line.startsWith("event:"))?.slice(6).trim();
      const data = lines.find((line) => line.startsWith("data:"))?.slice(5).trim();
      if (event && data) onEvent(event, JSON.parse(data) as Record<string, unknown>);
    }
    if (done) return;
  }
}

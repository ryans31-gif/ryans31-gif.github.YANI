import { describe, expect, it, vi } from "vitest";

import { ApiClient, type AccessTokenProvider } from "../api/client";
import { assembleStream, SseParser } from "../api/sse";

function tokens(): AccessTokenProvider {
  return {
    getAccessToken: vi.fn(async () => "test-token"),
    clearSession: vi.fn(async () => undefined),
  };
}

describe("API client", () => {
  it("adds authentication and returns typed data", async () => {
    const fetchImplementation = vi.fn(async (_input: string | URL | Request, init?: RequestInit) => {
      expect(new Headers(init?.headers).get("Authorization")).toBe("Bearer test-token");
      return new Response(JSON.stringify([{ provider: "mock", model: "mock-v1", enabled: true, supports_streaming: true }]), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    });
    const client = new ApiClient({
      baseUrl: () => "http://localhost/api/v1/",
      tokenProvider: tokens(),
      fetchImplementation,
    });
    await expect(client.listModels()).resolves.toEqual([
      { provider: "mock", model: "mock-v1", enabled: true, supports_streaming: true },
    ]);
    expect(fetchImplementation).toHaveBeenCalledOnce();
  });

  it("clears an unauthorized session and returns a typed error", async () => {
    const tokenProvider = tokens();
    const client = new ApiClient({
      baseUrl: () => "http://localhost/api/v1",
      tokenProvider,
      fetchImplementation: vi.fn(async () =>
        new Response(JSON.stringify({ detail: "Expired", code: "authentication_failed" }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    });
    await expect(client.getSession()).rejects.toMatchObject({
      status: 401,
      code: "authentication_failed",
    });
    expect(tokenProvider.clearSession).toHaveBeenCalledOnce();
  });

  it("assembles streamed response tokens", async () => {
    const stream = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(new TextEncoder().encode('event: start\ndata: {"message_id":"m1"}\n\n'));
        controller.enqueue(new TextEncoder().encode('event: token\ndata: {"delta":"Hello "}\n\nevent: token\ndata: {"delta":"world"}\n\n'));
        controller.enqueue(new TextEncoder().encode('event: complete\ndata: {"status":"completed"}\n\n'));
        controller.close();
      },
    });
    const client = new ApiClient({
      baseUrl: () => "http://localhost/api/v1",
      tokenProvider: tokens(),
      fetchImplementation: vi.fn(async () => new Response(stream, { status: 200 })),
    });
    const events = [];
    for await (const event of client.streamChat("hello", "conversation", undefined)) {
      events.push(event);
    }
    expect(assembleStream(events)).toBe("Hello world");
    expect(events.map((event) => event.event)).toEqual(["start", "token", "token", "complete"]);
  });

  it("propagates request cancellation", async () => {
    const client = new ApiClient({
      baseUrl: () => "http://localhost/api/v1",
      tokenProvider: tokens(),
      fetchImplementation: vi.fn(
        async (_input: string | URL | Request, init?: RequestInit) =>
          new Promise<Response>((_resolve, reject) => {
            if (init?.signal?.aborted) {
              reject(new DOMException("Stopped", "AbortError"));
              return;
            }
            init?.signal?.addEventListener("abort", () => { reject(new DOMException("Stopped", "AbortError")); });
          }),
      ),
    });
    const controller = new AbortController();
    const request = client.listProjects(controller.signal);
    controller.abort();
    await expect(request).rejects.toMatchObject({ name: "AbortError" });
  });

  it("retries a transient GET failure but never retries chat writes", async () => {
    const fetchImplementation = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(new Response("unavailable", { status: 503 }))
      .mockResolvedValueOnce(Response.json([]));
    const client = new ApiClient({
      baseUrl: () => "http://localhost/api/v1",
      tokenProvider: tokens(),
      fetchImplementation,
      retries: 1,
    });
    await expect(client.listProjects()).resolves.toEqual([]);
    expect(fetchImplementation).toHaveBeenCalledTimes(2);

    fetchImplementation.mockReset();
    fetchImplementation.mockResolvedValue(new Response("unavailable", { status: 503 }));
    await expect(client.chat("question", "conversation")).rejects.toMatchObject({ status: 503 });
    expect(fetchImplementation).toHaveBeenCalledOnce();
  });
});

describe("SSE parser", () => {
  it("handles split events and rejects non-object data", () => {
    const parser = new SseParser();
    expect(parser.push('event: token\ndata: {"delta"')).toEqual([]);
    expect(parser.push(':"safe"}\n\n')).toEqual([{ event: "token", data: { delta: "safe" } }]);
    expect(() => parser.push("event: token\ndata: []\n\n")).toThrow("JSON object");
  });
});

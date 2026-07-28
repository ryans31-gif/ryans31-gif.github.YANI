import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { App } from "@/app/App";
import "@/features/chat/EngineeringChatPage";
import { authenticate, conversations, fetchMock, jsonResponse, messages, project, requestUrl, session, visit } from "@/test/fixtures";

function sseResponse(frames: string): Response {
  return new Response(frames, { status: 200, headers: { "Content-Type": "text/event-stream" } });
}

function baseHandler(extra: (url: string, init?: RequestInit) => Response | Promise<Response> | undefined) {
  return fetchMock((url, init) => {
    const override = extra(url, init);
    if (override) return override;
    if (url.endsWith("/auth/session")) return jsonResponse(session);
    if (url.endsWith(`/projects/${project.id}/conversations`)) return jsonResponse(conversations);
    if (url.endsWith(`/projects/${project.id}`)) return jsonResponse(project);
    if (url.endsWith("/conversations/conversation-1/messages")) return jsonResponse(messages);
    if (url.endsWith("/conversations/conversation-2/messages")) return jsonResponse([]);
    return jsonResponse({}, 404);
  });
}

describe("engineering chat", () => {
  it("selects a conversation without loading unrelated messages", async () => {
    authenticate();
    visit(`/projects/${project.id}/chat/conversation-1`);
    const fetchSpy = baseHandler(() => undefined);
    vi.stubGlobal("fetch", fetchSpy);
    const user = userEvent.setup();
    render(<App />);
    await user.click(await screen.findByRole("link", { name: /Database strategy/ }));
    expect(await screen.findByRole("heading", { name: "Database strategy" })).toBeInTheDocument();
    expect(fetchSpy.mock.calls.some(([input]) => requestUrl(input).endsWith("conversation-2/messages"))).toBe(true);
  });

  it("sends a non-streaming message and reconciles persistence", async () => {
    authenticate();
    localStorage.setItem("yani.interface-settings", JSON.stringify({ streaming: false }));
    visit(`/projects/${project.id}/chat/conversation-2`);
    let messageReads = 0;
    vi.stubGlobal("fetch", baseHandler((url, init) => {
      if (url.endsWith("conversation-2/messages")) {
        messageReads += 1;
        return jsonResponse(messageReads > 1 ? [{ ...messages[1], id: "persisted-answer", conversation_id: "conversation-2", content: "Persisted mock answer" }] : []);
      }
      if (url.endsWith("/chat") && init?.method === "POST") return jsonResponse({ conversation_id: "conversation-2", message_id: "persisted-answer", content: "Persisted mock answer", provider: "mock", model: "mock-engineer-v1", intent: "architecture", status: "completed", created_at: new Date().toISOString(), input_token_count: 4, output_token_count: 3 });
      return undefined;
    }));
    const user = userEvent.setup();
    render(<App />);
    const composer = await screen.findByLabelText("Message Yani AI");
    await user.type(composer, "Review the service boundary");
    await user.click(screen.getByRole("button", { name: "Send ↑" }));
    expect(await screen.findByText("Persisted mock answer")).toBeInTheDocument();
    expect(messageReads).toBeGreaterThan(1);
  });

  it("assembles streamed response tokens in order", async () => {
    authenticate();
    visit(`/projects/${project.id}/chat/conversation-2`);
    let messageReads = 0;
    const frames = [
      'event: start\ndata: {"message_id":"temp","provider":"mock","model":"mock-engineer-v1"}\n\n',
      'event: token\ndata: {"delta":"Mock streamed "}\n\n',
      'event: token\ndata: {"delta":"answer"}\n\n',
      'event: complete\ndata: {"message_id":"saved","provider":"mock","model":"mock-engineer-v1","status":"completed"}\n\n',
    ].join("");
    vi.stubGlobal("fetch", baseHandler((url, init) => {
      if (url.endsWith("conversation-2/messages")) {
        messageReads += 1;
        return jsonResponse(messageReads > 1 ? [{ ...messages[1], id: "saved", conversation_id: "conversation-2", content: "Mock streamed answer" }] : []);
      }
      if (url.endsWith("/chat/stream") && init?.method === "POST") return sseResponse(frames);
      return undefined;
    }));
    const user = userEvent.setup();
    render(<App />);
    await user.type(await screen.findByLabelText("Message Yani AI"), "Stream a response");
    await user.click(screen.getByRole("button", { name: "Send ↑" }));
    expect(await screen.findByText("Mock streamed answer")).toBeInTheDocument();
  });

  it("stops an active stream and prevents further updates", async () => {
    authenticate();
    visit(`/projects/${project.id}/chat/conversation-2`);
    let streamSignal: AbortSignal | null = null;
    vi.stubGlobal("fetch", baseHandler((url, init) => {
      if (url.endsWith("/chat/stream")) {
        streamSignal = init?.signal ?? null;
        const encoder = new TextEncoder();
        const body = new ReadableStream<Uint8Array>({ start(controller) { controller.enqueue(encoder.encode('event: start\ndata: {"provider":"mock","model":"mock"}\n\nevent: token\ndata: {"delta":"Partial"}\n\n')); init?.signal?.addEventListener("abort", () => controller.error(new DOMException("Stopped", "AbortError"))); } });
        return new Response(body, { headers: { "Content-Type": "text/event-stream" } });
      }
      return undefined;
    }));
    const user = userEvent.setup();
    render(<App />);
    await user.type(await screen.findByLabelText("Message Yani AI"), "Long response");
    await user.click(screen.getByRole("button", { name: "Send ↑" }));
    await user.click(await screen.findByRole("button", { name: "■ Stop generation" }));
    expect((streamSignal as AbortSignal | null)?.aborted).toBe(true);
    expect(await screen.findByText(/Partial|Generation stopped/)).toBeInTheDocument();
  });

  it("offers retry after a failed response", async () => {
    authenticate();
    visit(`/projects/${project.id}/chat/conversation-2`);
    let attempts = 0;
    vi.stubGlobal("fetch", baseHandler((url) => {
      if (url.endsWith("conversation-2/messages")) {
        return jsonResponse(attempts > 1 ? [{ ...messages[1]!, id: "ok", conversation_id: "conversation-2", content: "Recovered" }] : []);
      }
      if (url.endsWith("/chat/stream")) {
        attempts += 1;
        return attempts === 1
          ? sseResponse('event: start\ndata: {"provider":"mock"}\n\nevent: error\ndata: {"detail":"Provider timeout"}\n\n')
          : sseResponse('event: start\ndata: {"provider":"mock"}\n\nevent: token\ndata: {"delta":"Recovered"}\n\nevent: complete\ndata: {"message_id":"ok","status":"completed"}\n\n');
      }
      return undefined;
    }));
    const user = userEvent.setup();
    render(<App />);
    await user.type(await screen.findByLabelText("Message Yani AI"), "Retry this");
    await user.click(screen.getByRole("button", { name: "Send ↑" }));
    await user.click(await screen.findByRole("button", { name: "Retry response" }));
    expect(await screen.findByText("Recovered")).toBeInTheDocument();
    expect(attempts).toBe(2);
  });
});

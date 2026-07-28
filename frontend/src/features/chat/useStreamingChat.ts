import { useCallback, useEffect, useRef, useState } from "react";

import { chatApi } from "@/features/chat/api";
import { ApiError, streamJsonEvents } from "@/shared/api/http-client";
import type { Message } from "@/shared/types/api";

export type ChatLifecycle = "idle" | "connecting" | "sending" | "streaming" | "completed" | "cancelled" | "failed";

interface Options {
  conversationId: string;
  streaming: boolean;
  onPersisted: () => Promise<unknown>;
}

function now(): string { return new Date().toISOString(); }

function transientMessage(id: string, conversationId: string, role: "user" | "assistant", content: string): Message {
  return { id, conversation_id: conversationId, role, content, status: role === "user" ? "completed" : "pending", model_name: null, provider_name: null, input_token_count: null, output_token_count: null, error_message: null, created_at: now(), updated_at: now() };
}

export function useStreamingChat({ conversationId, streaming, onPersisted }: Options) {
  const [lifecycle, setLifecycle] = useState<ChatLifecycle>("idle");
  const [transientMessages, setTransientMessages] = useState<Message[]>([]);
  const [transientConversationId, setTransientConversationId] = useState("");
  const controllerRef = useRef<AbortController | null>(null);
  const generationRef = useRef(0);

  const stop = useCallback(() => {
    generationRef.current += 1;
    controllerRef.current?.abort();
    controllerRef.current = null;
    setLifecycle("cancelled");
    setTransientMessages((messages) => messages.map((message) => message.role === "assistant" && message.status === "pending" ? { ...message, status: "cancelled", content: message.content || "Generation stopped." } : message));
  }, []);

  useEffect(() => {
    return () => {
      generationRef.current += 1;
      controllerRef.current?.abort();
      controllerRef.current = null;
    };
  }, [conversationId]);

  const send = useCallback(async (content: string) => {
    const normalized = content.trim();
    if (!normalized || controllerRef.current) return;
    const generation = generationRef.current + 1;
    generationRef.current = generation;
    const controller = new AbortController();
    controllerRef.current = controller;
    const userId = `user-${crypto.randomUUID()}`;
    const assistantId = `assistant-${crypto.randomUUID()}`;
    setTransientConversationId(conversationId);
    setTransientMessages([transientMessage(userId, conversationId, "user", normalized), transientMessage(assistantId, conversationId, "assistant", "")]);
    setLifecycle(streaming ? "connecting" : "sending");
    let receivedEvent = false;

    const updateAssistant = (update: (message: Message) => Message) => {
      if (generationRef.current !== generation) return;
      setTransientMessages((messages) => messages.map((message) => message.id === assistantId ? update(message) : message));
    };

    try {
      if (streaming) {
        await streamJsonEvents("/chat/stream", { conversation_id: conversationId, content: normalized }, controller.signal, ({ event, data }) => {
          if (generationRef.current !== generation) return;
          receivedEvent = true;
          if (event === "start") {
            setLifecycle("streaming");
            updateAssistant((message) => ({ ...message, provider_name: typeof data.provider === "string" ? data.provider : null, model_name: typeof data.model === "string" ? data.model : null }));
          } else if (event === "token" && typeof data.delta === "string") {
            const delta = data.delta;
            updateAssistant((message) => ({ ...message, content: `${message.content}${delta}` }));
          } else if (event === "complete") {
            updateAssistant((message) => ({ ...message, id: typeof data.message_id === "string" ? data.message_id : message.id, status: "completed", input_token_count: typeof data.input_token_count === "number" ? data.input_token_count : null, output_token_count: typeof data.output_token_count === "number" ? data.output_token_count : null }));
          } else if (event === "error") {
            throw new ApiError(502, typeof data.detail === "string" ? data.detail : "The model stream failed.");
          }
        });
      } else {
        const response = await chatApi.send(conversationId, normalized, controller.signal);
        updateAssistant((message) => ({ ...message, id: response.message_id, content: response.content, status: response.status, provider_name: response.provider, model_name: response.model, input_token_count: response.input_token_count, output_token_count: response.output_token_count }));
      }
      if (generationRef.current !== generation) return;
      setLifecycle("completed");
      await onPersisted();
      if (generationRef.current === generation) setTransientMessages([]);
    } catch (error) {
      let caught: unknown = error;
      if (controller.signal.aborted || generationRef.current !== generation) return;
      if (streaming && !receivedEvent && caught instanceof ApiError && [404, 405, 501].includes(caught.status)) {
        try {
          const response = await chatApi.send(conversationId, normalized, controller.signal);
          updateAssistant((message) => ({ ...message, id: response.message_id, content: response.content, status: response.status, provider_name: response.provider, model_name: response.model }));
          setLifecycle("completed");
          await onPersisted();
          setTransientMessages([]);
          return;
        } catch (fallbackError) {
          caught = fallbackError;
        }
      }
      const message = caught instanceof ApiError ? caught.message : "The response was interrupted. Please retry.";
      updateAssistant((assistant) => ({ ...assistant, status: "failed", content: assistant.content || message, error_message: message }));
      setLifecycle("failed");
    } finally {
      if (controllerRef.current === controller) controllerRef.current = null;
    }
  }, [conversationId, onPersisted, streaming]);

  const active = transientConversationId === conversationId;
  return { lifecycle: active ? lifecycle : "idle", transientMessages: active ? transientMessages : [], send, stop, busy: active && ["connecting", "sending", "streaming"].includes(lifecycle) };
}

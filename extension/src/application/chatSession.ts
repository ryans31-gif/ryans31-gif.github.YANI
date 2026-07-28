import { randomUUID } from "node:crypto";

import type { ApiClient } from "../api/client";
import type { ContextBundle } from "../core/types";
import type { SafeLogger } from "../logging/logger";
import type { OperationController } from "../operations/operationController";
import type { ProjectManager } from "../projects/projectManager";
import { parseChangeProposal } from "../proposals/parser";
import type { ProposalStore } from "../proposals/proposalStore";
import type { ChatViewProvider } from "../ui/chatView";
import { formatContextForPrompt } from "../context/collector";

export class ChatSession {
  private activeConversationId: string | undefined;

  public constructor(
    private readonly api: ApiClient,
    private readonly projects: ProjectManager,
    private readonly view: ChatViewProvider,
    private readonly operations: OperationController,
    private readonly proposals: ProposalStore,
    private readonly logger: SafeLogger,
    private readonly streamingEnabled: () => boolean,
    private readonly showMetadata: () => boolean,
  ) {}

  public get conversationId(): string | undefined {
    return this.activeConversationId;
  }

  public async refresh(): Promise<void> {
    await this.view.setProject(this.projects.current);
    if (this.projects.current === undefined) {
      await this.view.setConversations([]);
      await this.view.setMessages([]);
      this.activeConversationId = undefined;
      return;
    }
    const conversations = await this.projects.conversations();
    if (
      this.activeConversationId === undefined ||
      !conversations.some((conversation) => conversation.id === this.activeConversationId)
    ) {
      this.activeConversationId = conversations[0]?.id;
    }
    await this.view.setConversations(conversations, this.activeConversationId);
    if (this.activeConversationId === undefined) {
      await this.view.setMessages([]);
    } else {
      await this.view.setMessages(await this.api.listMessages(this.activeConversationId));
    }
  }

  public async newConversation(title = "New engineering conversation"): Promise<string> {
    const project = this.projects.current;
    if (project === undefined) {
      throw new Error("Associate this workspace with a Yani AI project first");
    }
    const conversation = await this.api.createConversation(project.id, title);
    this.activeConversationId = conversation.id;
    await this.refresh();
    return conversation.id;
  }

  public async selectConversation(id: string): Promise<void> {
    const conversations = await this.projects.conversations();
    if (!conversations.some((conversation) => conversation.id === id)) {
      throw new Error("The selected conversation does not belong to the associated project");
    }
    this.activeConversationId = id;
    await this.refresh();
  }

  public async send(
    question: string,
    options: { context?: ContextBundle; expectsProposal?: boolean } = {},
  ): Promise<void> {
    const operation = this.operations.begin();
    const requestId = randomUUID();
    const finished = this.logger.timed("chat", { requestId });
    try {
      const conversationId =
        this.activeConversationId ?? (await this.newConversation(question.trim().slice(0, 80)));
      const prompt = buildPrompt(question, options.context, options.expectsProposal ?? false);
      await this.view.addMessage(`${requestId}-user`, "user", question);
      await this.view.setBusy(true);
      const content = this.streamingEnabled()
        ? await this.stream(prompt, conversationId, requestId, operation.signal)
        : await this.generate(prompt, conversationId, operation.signal);
      if (!this.operations.isCurrent(operation.generation)) {
        return;
      }
      if (options.expectsProposal) {
        const proposal = parseChangeProposal(content);
        this.proposals.add(proposal);
        await this.view.showProposal(proposal);
      } else {
        await this.view.showSuggestions([
          "Explain the main tradeoff",
          "Suggest a testing strategy",
          "What assumption should I verify next?",
        ]);
      }
    } catch (error) {
      if (operation.signal.aborted) {
        await this.view.showError("Yani AI operation stopped.", false);
      } else {
        this.logger.error("Chat operation failed", error, { operation: "chat", requestId });
        await this.view.showError(safeError(error), true);
        throw error;
      }
    } finally {
      operation.finish();
      await this.view.setBusy(false);
      finished();
    }
  }

  private async generate(
    prompt: string,
    conversationId: string,
    signal: AbortSignal,
  ): Promise<string> {
    const response = await this.api.chat(prompt, conversationId, signal);
    const metadata = this.showMetadata()
      ? `${response.provider} · ${response.model} · ${response.status}`
      : "";
    await this.view.addMessage(response.message_id, "assistant", response.content, metadata);
    return response.content;
  }

  private async stream(
    prompt: string,
    conversationId: string,
    requestId: string,
    signal: AbortSignal,
  ): Promise<string> {
    let content = "";
    let messageId = `${requestId}-assistant`;
    let metadata = "Streaming";
    await this.view.startStreaming(messageId, metadata);
    for await (const event of this.api.streamChat(prompt, conversationId, signal)) {
      if (event.event === "start") {
        const backendId = stringField(event.data, "message_id");
        if (backendId !== undefined) {
          messageId = backendId;
        }
        metadata = this.showMetadata()
          ? [stringField(event.data, "provider"), stringField(event.data, "model"), "streaming"]
              .filter(Boolean)
              .join(" · ")
          : "";
      } else if (event.event === "token") {
        content += stringField(event.data, "delta") ?? "";
        await this.view.appendStream(`${requestId}-assistant`, content);
      } else if (event.event === "complete") {
        metadata = this.showMetadata()
          ? [
              stringField(event.data, "provider"),
              stringField(event.data, "model"),
              stringField(event.data, "status"),
            ]
              .filter(Boolean)
              .join(" · ")
          : "";
      } else if (event.event === "error") {
        throw new Error(stringField(event.data, "detail") ?? "The response stream failed");
      }
    }
    await this.view.completeStream(`${requestId}-assistant`, content, metadata);
    this.logger.debug("Stream assembled", {
      operation: "chat.stream",
      requestId,
      ...(messageId === `${requestId}-assistant` ? {} : { proposalId: messageId }),
    });
    return content;
  }
}

function buildPrompt(question: string, context: ContextBundle | undefined, expectsProposal: boolean): string {
  const contextual = context === undefined ? question.trim() : formatContextForPrompt(context, question);
  if (!expectsProposal) {
    return contextual;
  }
  const primary = context?.items[0];
  const mockPayload = Buffer.from(
    JSON.stringify({
      task: question.trim(),
      path: primary?.relativePath ?? "yani-proposal.txt",
      language: primary?.language ?? "text",
      original: primary?.content ?? "",
      selected: primary?.selectedContent,
      range: primary?.selection,
    }),
    "utf8",
  ).toString("base64");
  return `${contextual}\n\nReturn only one JSON object matching this contract: proposal_id, title, summary, rationale, assumptions (string array), risks (string array), files (string array), operations (non-empty array of create/update/rename/delete full-content operations), expected_result, testing_recommendations (string array), and status='proposed'. Update/delete/rename operations must include the exact expectedContent supplied above. Do not use absolute paths or parent traversal. Do not wrap the JSON in prose.\n<yani_extension_proposal_request encoding="base64">${mockPayload}</yani_extension_proposal_request>`;
}

function stringField(value: Readonly<Record<string, unknown>>, key: string): string | undefined {
  const field = value[key];
  return typeof field === "string" ? field : undefined;
}

function safeError(error: unknown): string {
  return error instanceof Error ? error.message : "Yani AI operation failed";
}

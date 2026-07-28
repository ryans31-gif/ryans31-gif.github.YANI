import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState, type KeyboardEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { chatApi } from "@/features/chat/api";
import { useStreamingChat } from "@/features/chat/useStreamingChat";
import { projectApi } from "@/features/projects/api";
import { ProposalCard } from "@/features/proposals/ProposalCard";
import { useSettings } from "@/features/settings/SettingsProvider";
import { formatTime } from "@/shared/lib/format";
import type { Message, Proposal, ProposalStatus } from "@/shared/types/api";
import { EmptyState, ErrorState, LoadingState } from "@/shared/ui/AsyncState";
import { MarkdownContent } from "@/shared/ui/MarkdownContent";

function MessageBubble({ message, onRetry }: { message: Message; onRetry?: () => void }) {
  return <article className={`message message--${message.role}`} data-status={message.status}><header><div className="message-avatar" aria-hidden="true">{message.role === "assistant" ? "Y" : message.role === "user" ? "U" : "i"}</div><div><b>{message.role === "assistant" ? "Yani AI" : message.role === "user" ? "You" : "System notice"}</b><small>{formatTime(message.created_at)}{message.model_name ? ` · ${message.model_name}` : ""}</small></div><span className={`message-status message-status--${message.status}`}>{message.status}</span></header><div className="message__body">{message.role === "assistant" ? <MarkdownContent>{message.content || "Thinking through the engineering context…"}</MarkdownContent> : <p>{message.content}</p>}</div>{message.status === "failed" && onRetry && <button className="button button--secondary" type="button" onClick={onRetry}>Retry response</button>}</article>;
}

const decisionProposal: Proposal = {
  id: "decision-checkpoint",
  title: "Confirm the recommended engineering direction",
  recommendation: "Treat the latest assistant recommendation as a proposal until you explicitly approve it.",
  rationale: "Separating planning from authorized execution creates a durable decision trail and prevents accidental consequential actions.",
  assumptions: ["The current project context is accurate", "No machine action is authorized"],
  alternatives: ["Request another option", "Continue discussion without deciding"],
  tradeoffs: ["Adds a deliberate review step", "Improves traceability"],
  risks: ["An outdated project brief can produce a weak recommendation"],
  requiredDecision: "Approve, modify, reject, or discuss the current direction.",
  status: "proposed",
};

export function EngineeringChatPage() {
  const { projectId = "", conversationId } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { settings, updateSettings } = useSettings();
  const [draft, setDraft] = useState("");
  const [proposalStatus, setProposalStatus] = useState<ProposalStatus>("proposed");
  const [renaming, setRenaming] = useState(false);
  const [titleDraft, setTitleDraft] = useState("");
  const [historyWindow, setHistoryWindow] = useState({ conversationId: "", count: settings.historyLimit });
  const project = useQuery({ queryKey: ["project", projectId], queryFn: () => projectApi.get(projectId), enabled: Boolean(projectId) });
  const conversations = useQuery({ queryKey: ["conversations", projectId], queryFn: () => projectApi.conversations(projectId), enabled: Boolean(projectId) });
  const messages = useQuery({ queryKey: ["messages", conversationId], queryFn: () => chatApi.messages(conversationId ?? ""), enabled: Boolean(conversationId) });
  const createConversation = useMutation({ mutationFn: (title: string) => chatApi.createConversation(projectId, title), onSuccess: (conversation) => { void queryClient.invalidateQueries({ queryKey: ["conversations", projectId] }).then(() => navigate(`/projects/${projectId}/chat/${conversation.id}`, { replace: true })); } });
  const renameConversation = useMutation({
    mutationFn: ({ id, title }: { id: string; title: string }) => chatApi.rename(id, title),
    onSuccess: () => {
      setRenaming(false);
      void queryClient.invalidateQueries({ queryKey: ["conversations", projectId] });
    },
  });
  const refreshMessages = async () => queryClient.invalidateQueries({ queryKey: ["messages", conversationId] });
  const stream = useStreamingChat({ conversationId: conversationId ?? "", streaming: settings.streaming, onPersisted: refreshMessages });
  const visibleMessageCount = historyWindow.conversationId === conversationId ? historyWindow.count : settings.historyLimit;
  const persistedMessages = useMemo(() => (messages.data ?? []).slice(-visibleMessageCount), [messages.data, visibleMessageCount]);
  const displayedMessages = useMemo(() => [...persistedMessages, ...stream.transientMessages], [persistedMessages, stream.transientMessages]);
  const selectedConversation = conversations.data?.find((item) => item.id === conversationId);
  const awaitingDecision = displayedMessages.some((message) => message.role === "assistant" && message.status === "completed") && proposalStatus === "proposed";

  const send = async (content = draft) => {
    if (!conversationId || stream.busy || !content.trim()) return;
    setDraft("");
    await stream.send(content);
  };
  const handleComposerKey = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); void send(); }
  };
  const recordDecision = (status: Extract<ProposalStatus, "approved" | "modified" | "rejected">, note?: string) => {
    setProposalStatus(status);
    const action = status === "approved" ? "Approve the proposal." : status === "rejected" ? "Reject the proposal." : `Modify the proposal: ${note ?? "Please discuss alternatives."}`;
    void send(action);
  };
  if (project.isLoading) return <LoadingState label="Opening engineering workspace" />;
  if (project.isError || !project.data) return <main className="page"><ErrorState message="The project workspace is unavailable." onRetry={() => void project.refetch()} /></main>;
  const projectValue = project.data;
  return <main className={`chat-workspace ${settings.contextCollapsed ? "chat-workspace--context-collapsed" : ""} ${settings.projectNavigationCollapsed ? "chat-workspace--navigation-collapsed" : ""}`}>
    <aside className="chat-nav" aria-label="Project conversations"><div className="chat-nav__project"><Link to={`/projects/${projectId}`} aria-label="Back to project">←</Link><div className="project-mark">{projectValue.name.slice(0, 2).toUpperCase()}</div><div><small>Project</small><b>{projectValue.name}</b></div><button className="icon-button" type="button" aria-label="Collapse project navigation" onClick={() => updateSettings({ projectNavigationCollapsed: true })}>‹</button></div><nav className="project-tabs" aria-label="Project sections"><Link to={`/projects/${projectId}`}>Overview</Link><Link className="active" to={`/projects/${projectId}/chat`}>Engineering chat</Link><Link to={`/projects/${projectId}/history`}>History</Link></nav><div className="chat-nav__heading"><span>Conversations</span><button type="button" aria-label="New conversation" onClick={() => createConversation.mutate("New engineering conversation")}>+</button></div><div className="conversation-nav">{conversations.isLoading && <small>Loading…</small>}{conversations.data?.map((conversation) => <Link className={conversation.id === conversationId ? "active" : ""} key={conversation.id} to={`/projects/${projectId}/chat/${conversation.id}`}><span>◇</span><div><b>{conversation.title}</b><small>{new Date(conversation.updated_at).toLocaleDateString()}</small></div></Link>)}</div><div className="chat-nav__tasks"><span>Project tasks</span><p>Task tracking will appear when the backend exposes it.</p></div></aside>
    <section className="conversation-pane" aria-label="Engineering conversation"><header className="conversation-header"><div><p className="eyebrow">Engineering conversation</p>{renaming && conversationId ? <form className="rename-conversation" onSubmit={(event) => { event.preventDefault(); if (titleDraft.trim()) renameConversation.mutate({ id: conversationId, title: titleDraft.trim() }); }}><label className="sr-only" htmlFor="conversation-title">Conversation title</label><input id="conversation-title" maxLength={200} value={titleDraft} onChange={(event) => setTitleDraft(event.target.value)} autoFocus /><button className="button button--primary" type="submit" disabled={!titleDraft.trim() || renameConversation.isPending}>Save</button><button className="button button--ghost" type="button" onClick={() => setRenaming(false)}>Cancel</button></form> : <div className="conversation-title"><h1>{selectedConversation?.title ?? "New conversation"}</h1>{selectedConversation && <button className="icon-button" type="button" aria-label="Rename conversation" onClick={() => { setTitleDraft(selectedConversation.title); setRenaming(true); }}>✎</button>}</div>}</div><div className="connection-state" data-state={awaitingDecision ? "waiting" : stream.lifecycle} role="status" aria-live="polite" aria-atomic="true"><span aria-hidden="true" />{awaitingDecision ? "Waiting for approval" : stream.lifecycle === "idle" ? "Ready" : stream.lifecycle}</div></header>
      <div className="message-list" aria-live="polite" aria-busy={stream.busy}>{!conversationId && <EmptyState title="Start a focused conversation" description="Create a thread for architecture, debugging, planning, or an engineering decision." action={<button className="button button--primary" type="button" disabled={createConversation.isPending} onClick={() => createConversation.mutate("New engineering conversation")}>{createConversation.isPending ? "Creating…" : "Start conversation"}</button>} />}{conversationId && messages.isLoading && <LoadingState label="Loading messages" />}{conversationId && messages.isError && <ErrorState message="Messages could not be loaded." onRetry={() => void messages.refetch()} />}{messages.data && messages.data.length > visibleMessageCount && <button className="button button--ghost load-earlier" type="button" onClick={() => setHistoryWindow({ conversationId: conversationId ?? "", count: visibleMessageCount + settings.historyLimit })}>Load earlier messages</button>}{conversationId && !messages.isLoading && displayedMessages.length === 0 && <div className="conversation-welcome"><div className="assistant-orb">Y</div><p className="eyebrow">Context loaded</p><h2>What are we solving today?</h2><p>I can help with architecture, debugging, databases, networking, testing, AI, and software engineering decisions.</p><div>{["Review the project architecture", "Identify the biggest technical risk", "Plan the next implementation milestone"].map((prompt) => <button key={prompt} type="button" onClick={() => void send(prompt)}>{prompt}<span>→</span></button>)}</div></div>}{displayedMessages.map((message) => <MessageBubble key={message.id} message={message} onRetry={message.status === "failed" ? () => void send([...displayedMessages].reverse().find((item: Message) => item.role === "user")?.content ?? "Please retry the previous response.") : undefined} />)}{conversationId && displayedMessages.some((message) => message.role === "assistant" && message.status === "completed") && <ProposalCard proposal={{ ...decisionProposal, status: proposalStatus }} onDecision={recordDecision} />}</div>
      <footer className="composer"><div className="composer__box"><textarea aria-label="Message Yani AI" placeholder={conversationId ? "Ask an engineering question…" : "Create a conversation to begin"} rows={3} value={draft} disabled={!conversationId || stream.busy} maxLength={100000} onChange={(event) => setDraft(event.target.value)} onKeyDown={handleComposerKey} /><div className="composer__tools"><span>{draft.length.toLocaleString()} / 100,000 · Enter to send, Shift+Enter for newline</span>{stream.busy ? <button className="button button--danger" type="button" onClick={stream.stop}>■ Stop generation</button> : <button className="button button--primary" type="button" disabled={!conversationId || !draft.trim()} onClick={() => void send()}>Send ↑</button>}</div></div><p>Yani can make mistakes. Review recommendations before approval.</p></footer>
    </section>
    <aside className="context-panel" aria-label="Project context"><header><div><p className="eyebrow">Project context</p><h2>Grounding</h2></div><button className="icon-button" type="button" aria-label="Collapse project context" onClick={() => updateSettings({ contextCollapsed: true })}>×</button></header><dl className="context-list"><div><dt>Description</dt><dd>{projectValue.description || "Not provided"}</dd></div><div><dt>Technology stack</dt><dd><span className="tag-list">{projectValue.technology_stack.map((item) => <span key={item}>{item}</span>)}</span></dd></div><div><dt>Current stage</dt><dd>{projectValue.stage}</dd></div><div><dt>Requirements</dt><dd>{projectValue.requirements || "No requirements captured"}</dd></div><div><dt>Decisions</dt><dd>{projectValue.decisions || "No decisions recorded"}</dd></div><div><dt>Risks</dt><dd>{projectValue.risks || "No risks recorded"}</dd></div><div><dt>Active model</dt><dd><span className="model-chip">● {settings.selectedModel ?? "Server default"}</span></dd></div></dl></aside>
    {settings.projectNavigationCollapsed && <button className="project-nav-reopen" type="button" onClick={() => updateSettings({ projectNavigationCollapsed: false })}>Conversations</button>}
    {settings.contextCollapsed && <button className="context-reopen" type="button" onClick={() => updateSettings({ contextCollapsed: false })}>Context</button>}
  </main>;
}

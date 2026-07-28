import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";

import { projectApi } from "@/features/projects/api";
import { formatDate } from "@/shared/lib/format";
import { EmptyState, ErrorState, LoadingState } from "@/shared/ui/AsyncState";

export function ConversationHistoryPage() {
  const { projectId = "" } = useParams();
  const project = useQuery({ queryKey: ["project", projectId], queryFn: () => projectApi.get(projectId) });
  const conversations = useQuery({ queryKey: ["conversations", projectId], queryFn: () => projectApi.conversations(projectId) });
  return <main className="page page--narrow"><nav className="breadcrumbs"><Link to={`/projects/${projectId}`}>{project.data?.name ?? "Project"}</Link><span>/</span><span>Conversation history</span></nav><header className="page-header"><div><p className="eyebrow">Project memory</p><h1>Conversation history</h1><p>Open only the conversation you need; messages load on demand.</p></div><Link className="button button--primary" to={`/projects/${projectId}/chat`}>+ New conversation</Link></header>{conversations.isLoading && <LoadingState label="Loading conversation history" />}{conversations.isError && <ErrorState message="Conversation history is unavailable." onRetry={() => void conversations.refetch()} />}{conversations.data?.length === 0 && <EmptyState title="No history yet" description="Your completed engineering conversations will appear here." />}{conversations.data && <div className="history-list">{conversations.data.map((conversation) => <Link key={conversation.id} to={`/projects/${projectId}/chat/${conversation.id}`}><span className="conversation-icon">◇</span><div><h2>{conversation.title}</h2><p>Created {formatDate(conversation.created_at)} · Last activity {formatDate(conversation.updated_at)}</p></div><span className={`status-badge status-badge--${conversation.status}`}>{conversation.status}</span></Link>)}</div>}</main>;
}

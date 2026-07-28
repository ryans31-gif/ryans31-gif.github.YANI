import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";

import { projectApi } from "@/features/projects/api";
import { formatDate } from "@/shared/lib/format";
import { EmptyState, ErrorState, LoadingState } from "@/shared/ui/AsyncState";

export function ProjectOverviewPage() {
  const { projectId = "" } = useParams();
  const project = useQuery({ queryKey: ["project", projectId], queryFn: ({ signal }) => projectApi.get(projectId, signal), enabled: Boolean(projectId) });
  const conversations = useQuery({ queryKey: ["conversations", projectId], queryFn: () => projectApi.conversations(projectId), enabled: Boolean(projectId) });
  if (project.isLoading) return <LoadingState label="Loading project workspace" />;
  if (project.isError || !project.data) return <main className="page"><ErrorState message="This project could not be loaded or you no longer have access." onRetry={() => void project.refetch()} /></main>;
  const value = project.data;
  return (
    <main className="page">
      <nav className="breadcrumbs" aria-label="Breadcrumb"><Link to="/">Projects</Link><span>/</span><span>{value.name}</span></nav>
      <header className="project-hero"><div><div className="project-mark project-mark--large">{value.name.slice(0, 2).toUpperCase()}</div><div><p className="eyebrow">{value.stage} · {value.status}</p><h1>{value.name}</h1><p>{value.description}</p></div></div><Link className="button button--primary" to={`/projects/${value.id}/chat`}>Open engineering chat →</Link></header>
      <div className="overview-grid"><section className="panel"><p className="eyebrow">Engineering brief</p><h2>Problem and users</h2><dl className="context-list"><div><dt>Problem statement</dt><dd>{value.problem_statement || "Not documented yet."}</dd></div><div><dt>Intended users</dt><dd>{value.intended_users || "Not documented yet."}</dd></div><div><dt>Requirements</dt><dd>{value.requirements || "No requirements captured yet."}</dd></div></dl></section><section className="panel"><p className="eyebrow">Technical context</p><h2>Current direction</h2><div className="tag-list tag-list--large">{value.technology_stack.map((item) => <span key={item}>{item}</span>)}</div><dl className="context-list"><div><dt>Learning mode</dt><dd>{value.learning_mode ? "Enabled" : "Disabled"}</dd></div><div><dt>Last activity</dt><dd>{formatDate(value.updated_at)}</dd></div></dl></section></div>
      <section className="section-block"><div className="section-title"><div><p className="eyebrow">Recent work</p><h2>Conversations</h2></div><Link to={`/projects/${value.id}/history`}>View history</Link></div>{conversations.isLoading && <LoadingState label="Loading conversations" />}{conversations.data?.length === 0 && <EmptyState title="No conversations yet" description="Start with the problem, architecture, or a decision you need to make." action={<Link className="button button--primary" to={`/projects/${value.id}/chat`}>Start conversation</Link>} />}{conversations.data && conversations.data.length > 0 && <div className="conversation-list">{conversations.data.slice(0, 5).map((conversation) => <Link key={conversation.id} to={`/projects/${value.id}/chat/${conversation.id}`}><div><span className="conversation-icon" aria-hidden="true">◇</span><div><b>{conversation.title}</b><small>Updated {formatDate(conversation.updated_at)}</small></div></div><span>Open →</span></Link>)}</div>}</section>
    </main>
  );
}

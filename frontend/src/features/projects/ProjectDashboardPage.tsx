import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";

import { projectApi } from "@/features/projects/api";
import { ApiError } from "@/shared/api/http-client";
import { formatDate } from "@/shared/lib/format";
import { EmptyState, ErrorState, LoadingState } from "@/shared/ui/AsyncState";

export function ProjectDashboardPage() {
  const queryClient = useQueryClient();
  const projects = useQuery({ queryKey: ["projects"], queryFn: projectApi.list });
  const archive = useMutation({
    mutationFn: projectApi.archive,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["projects"] }),
  });
  return (
    <main className="page page--dashboard">
      <header className="page-header"><div><p className="eyebrow">Workspace</p><h1>Your projects</h1><p>Continue an engineering conversation or shape something new.</p></div><Link className="button button--primary" to="/projects/new">+ New project</Link></header>
      <section className="metric-row" aria-label="Project summary"><div><strong>{projects.data?.filter((project) => project.status === "active").length ?? "—"}</strong><span>Active projects</span></div><div><strong>{projects.data?.reduce((sum, project) => sum + project.conversation_count, 0) ?? "—"}</strong><span>Conversations</span></div><div><strong>Mock</strong><span>Active provider</span></div></section>
      {projects.isLoading && <LoadingState label="Loading your projects" />}
      {projects.isError && <ErrorState message={projects.error instanceof ApiError ? projects.error.message : "Projects could not be loaded."} onRetry={() => void projects.refetch()} />}
      {projects.data?.length === 0 && <EmptyState title="Start your first project" description="Define the problem, choose your stack, and open a focused engineering conversation." action={<Link className="button button--primary" to="/projects/new">Create a project</Link>} />}
      {projects.data && projects.data.length > 0 && <div className="project-grid">{projects.data.map((project) => (
        <article className="project-card" key={project.id}>
          <div className="project-card__heading"><span className="project-mark">{project.name.slice(0, 2).toUpperCase()}</span><span className={`status-badge status-badge--${project.status}`}>{project.status}</span></div>
          <div><p className="eyebrow">{project.stage}</p><h2>{project.name}</h2><p>{project.description || "No description yet."}</p></div>
          <div className="tag-list">{project.technology_stack.slice(0, 4).map((item) => <span key={item}>{item}</span>)}</div>
          <dl className="project-meta"><div><dt>Last activity</dt><dd>{formatDate(project.updated_at)}</dd></div><div><dt>Conversations</dt><dd>{project.conversation_count}</dd></div></dl>
          <div className="next-action"><span aria-hidden="true">→</span><div><small>Recommended next action</small><p>{project.recommended_next_action}</p></div></div>
          <div className="card-actions"><Link className="button button--primary" to={`/projects/${project.id}`}>Open project</Link>{project.recent_conversation_id && <Link className="button button--secondary" to={`/projects/${project.id}/chat/${project.recent_conversation_id}`}>Continue</Link>} {project.status === "active" && <button className="button button--ghost" type="button" disabled={archive.isPending} onClick={() => archive.mutate(project.id)}>Archive</button>}</div>
        </article>
      ))}</div>}
    </main>
  );
}

import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";

import { approveOrchestration, cancelOrchestration, createOrchestration, getEvents, getResult, listAgents, listOrchestrations, listTasks, pauseOrchestration, requestChanges, resumeOrchestration } from "@/features/agents/api";
import { streamServerEvents } from "@/shared/api/http-client";
import type { AgentDefinition, AgentTask, OrchestrationEvent, OrchestrationRun, UnifiedAgentResult } from "@/shared/types/api";

export function AgentWorkspacePage() {
  const { projectId = "" } = useParams();
  const [agents, setAgents] = useState<AgentDefinition[]>([]);
  const [runs, setRuns] = useState<OrchestrationRun[]>([]);
  const [tasks, setTasks] = useState<AgentTask[]>([]);
  const [events, setEvents] = useState<OrchestrationEvent[]>([]);
  const [result, setResult] = useState<UnifiedAgentResult | null>(null);
  const [objective, setObjective] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<OrchestrationRun | null>(null);

  async function refresh() {
    try { setAgents(await listAgents()); setRuns(await listOrchestrations(projectId)); setError(null); } catch (reason) { setError(reason instanceof Error ? reason.message : "Unable to load agent workspace"); }
  }
  useEffect(() => {
    let cancelled = false;
    async function load() {
      if (!projectId) return;
      try {
        const [loadedAgents, loadedRuns] = await Promise.all([listAgents(), listOrchestrations(projectId)]);
        if (!cancelled) { setAgents(loadedAgents); setRuns(loadedRuns); setError(null); }
      } catch (reason) {
        if (!cancelled) setError(reason instanceof Error ? reason.message : "Unable to load agent workspace");
      }
    }
    void load();
    return () => { cancelled = true; };
  }, [projectId]);

  async function create() {
    if (!objective.trim()) return;
    if (!projectId) { setError("Open an Agent Workspace from a project to create an orchestration."); return; }
    try { const run = await createOrchestration({ project_id: projectId, title: "Engineering orchestration", objective, mode: "proposal", maximum_concurrent_agents: 3 }); setSelected(run); setObjective(""); await refresh(); } catch (reason) { setError(reason instanceof Error ? reason.message : "Unable to create orchestration"); }
  }
  async function act(action: (id: string) => Promise<OrchestrationRun>) { if (!selected) return; try { setSelected(await action(selected.id)); await refresh(); } catch (reason) { setError(reason instanceof Error ? reason.message : "Orchestration action failed"); } }
  useEffect(() => {
    if (!selected) return;
    const controller = new AbortController();
    void Promise.all([listTasks(selected.id).then(setTasks), getEvents(selected.id).then(setEvents), getResult(selected.id).then(setResult)])
      .then(() => streamServerEvents(`/api/v1/orchestrations/${selected.id}/stream`, controller.signal, (event, data) => {
        const sequence = typeof data.sequence === "number" ? data.sequence : undefined;
        if (sequence === undefined) return;
        setEvents((current) => current.some((item) => item.sequence === sequence) ? current : [...current, { sequence, event_type: event, data, created_at: new Date().toISOString() }]);
        if (["orchestration_completed", "task_failed", "orchestration_cancelled", "user_decision_required"].includes(event)) {
          void Promise.all([listTasks(selected.id), getResult(selected.id), listOrchestrations(projectId)]).then(([nextTasks, nextResult, nextRuns]) => {
            if (!controller.signal.aborted) { setTasks(nextTasks); setResult(nextResult); setRuns(nextRuns); setSelected(nextRuns.find((run) => run.id === selected.id) ?? selected); }
          });
        }
      }))
      .catch((reason) => { if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : "Unable to load orchestration details"); });
    return () => controller.abort();
  }, [projectId, selected]);

  return <main className="page agent-workspace"><header className="page__header"><div><p className="eyebrow">Specialist coordination</p><h1>Agent Workspace</h1><p>Bounded, reviewable specialist work with project and permission boundaries preserved.</p></div></header>
    {error && <p className="callout callout--danger" role="alert">{error}</p>}
    <section className="panel"><h2>Start orchestration</h2><label htmlFor="agent-objective">Project request</label><textarea id="agent-objective" value={objective} onChange={(event) => setObjective(event.target.value)} placeholder="Describe a multi-part engineering request" /><button className="button button--primary" type="button" onClick={() => void create()} disabled={!projectId || !objective.trim()}>Create task plan</button>{!projectId && <p className="muted">Select a project to create a plan. Global view is read-only.</p>}</section>
    <div className="agent-workspace__grid"><section className="panel"><div className="panel__header"><h2>Runs</h2><span className="badge">{runs.length}</span></div>{runs.length === 0 ? <p className="empty-state">No orchestration runs yet.</p> : runs.map((run) => <button key={run.id} className={`agent-run ${selected?.id === run.id ? "agent-run--selected" : ""}`} type="button" onClick={() => setSelected(run)}><b>{run.title}</b><small>{run.status} · {run.mode}</small></button>)}</section>
      <section className="panel"><div className="panel__header"><h2>Agent team</h2><span className="badge">{agents.filter((agent) => agent.enabled).length} enabled</span></div><div className="agent-list">{agents.map((agent) => <article className="agent-card" key={agent.id}><b>{agent.name}</b><small>{agent.role}</small><p>{agent.description}</p><span className="muted">{agent.model_name}</span></article>)}</div></section></div>
    {selected && <section className="panel"><div className="panel__header"><div><h2>{selected.title}</h2><p className="muted">{selected.status} · {selected.mode}</p></div><div className="button-row"><button className="button button--primary" type="button" onClick={() => void act(approveOrchestration)} disabled={selected.status === "running" || selected.status === "completed"}>Approve plan</button><button className="button button--ghost" type="button" onClick={() => void act(pauseOrchestration)}>Pause</button><button className="button button--ghost" type="button" onClick={() => void act(resumeOrchestration)}>Resume</button><button className="button button--danger" type="button" onClick={() => void act(cancelOrchestration)}>Cancel</button><button className="button button--ghost" type="button" onClick={() => { const feedback = window.prompt("What should be changed?"); if (feedback?.trim()) void act((id) => requestChanges(id, feedback)); }}>Request changes</button></div></div><p>{selected.objective}</p><h3>Task graph</h3><div className="task-list">{tasks.map((task) => <article className="task-card" key={task.id}><div><b>{task.title}</b><small>{task.required_capabilities.join(", ")}</small></div><span className={`status status--${task.status}`}>{task.status}</span></article>)}</div><h3>Live events</h3><div className="event-list" aria-live="polite">{events.map((event) => <p key={event.sequence}><b>#{event.sequence} {event.event_type}</b></p>)}</div>{result && <div className="callout"><h3>Unified result</h3><p>{result.summary}</p>{result.proposed_changes.length > 0 && <p><b>Structured proposals:</b> {result.proposed_changes.length}</p>}{result.required_tests.length > 0 && <p><b>Tests:</b> {result.required_tests.join(", ")}</p>}</div>}</section>}
  </main>;
}

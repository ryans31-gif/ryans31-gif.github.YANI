import { useEffect, useRef, useState } from "react";

import {
  approveExecutionPlan,
  cancelExecution,
  createExecutionPlan,
  getExecutionCapabilities,
  getExecutionHistory,
  getExecutionJob,
  queueExecution,
  rejectExecutionPlan,
  stopAllExecution,
  streamExecution,
  type CommandDraft,
} from "@/features/execution/api";
import { ExecutionJobPanel } from "@/features/execution/ExecutionJobPanel";
import { ExecutionPlanCard } from "@/features/execution/ExecutionPlanCard";
import { projectApi } from "@/features/projects/api";
import { ApiError } from "@/shared/api/http-client";
import type {
  ExecutionEvent,
  ExecutionJob,
  ExecutionPlan,
  Project,
  RunnerCapability,
  RunnerType,
} from "@/shared/types/api";
import { ErrorState, LoadingState } from "@/shared/ui/AsyncState";

const templates: Record<string, { title: string; purpose: string; command: CommandDraft }> = {
  tests: { title: "Run backend tests", purpose: "Verify the FastAPI service with its configured test suite.", command: { executable: "pytest", arguments: ["-q"], working_directory: "backend", expected_output: "A test summary and exit status", expected_changes: [], timeout_seconds: 900, network: { required: false, reason: null, allowed_hosts: [], credentials_required: false }, stop_plan_on_failure: true } },
  lint: { title: "Run backend lint", purpose: "Check the backend source against the configured Ruff policy.", command: { executable: "ruff", arguments: ["check", "."], working_directory: "backend", expected_output: "Lint diagnostics and exit status", expected_changes: [], timeout_seconds: 300, network: { required: false, reason: null, allowed_hosts: [], credentials_required: false }, stop_plan_on_failure: true } },
  types: { title: "Run backend type check", purpose: "Validate strict Python type contracts.", command: { executable: "mypy", arguments: ["src", "tests"], working_directory: "backend", expected_output: "Type-check summary and exit status", expected_changes: [], timeout_seconds: 600, network: { required: false, reason: null, allowed_hosts: [], credentials_required: false }, stop_plan_on_failure: true } },
  build: { title: "Build the web application", purpose: "Create the configured production frontend bundle.", command: { executable: "npm", arguments: ["run", "build"], working_directory: "frontend", expected_output: "TypeScript and Vite build summary", expected_changes: ["frontend/dist"], timeout_seconds: 900, network: { required: false, reason: null, allowed_hosts: [], credentials_required: false }, stop_plan_on_failure: true } },
};

function errorMessage(error: unknown): string {
  return error instanceof ApiError || error instanceof Error ? error.message : "The execution request failed.";
}

export function ExecutionPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState("");
  const [capabilities, setCapabilities] = useState<RunnerCapability[]>([]);
  const [runner, setRunner] = useState<RunnerType>("mock");
  const [plan, setPlan] = useState<ExecutionPlan | null>(null);
  const [job, setJob] = useState<ExecutionJob | null>(null);
  const [events, setEvents] = useState<ExecutionEvent[]>([]);
  const [history, setHistory] = useState<ExecutionJob[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const streamController = useRef<AbortController | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    void Promise.all([projectApi.list(), getExecutionCapabilities(), getExecutionHistory()])
      .then(([loadedProjects, loadedCapabilities, loadedHistory]) => {
        if (controller.signal.aborted) return;
        setProjects(loadedProjects); setProjectId(loadedProjects[0]?.id ?? ""); setCapabilities(loadedCapabilities); setHistory(loadedHistory);
        const preferred = loadedCapabilities.find((item) => item.runner_type === "docker" && item.available) ?? loadedCapabilities.find((item) => item.runner_type === "mock" && item.available) ?? loadedCapabilities.find((item) => item.available);
        if (preferred) setRunner(preferred.runner_type);
      })
      .catch((caught: unknown) => { if (!controller.signal.aborted) setError(errorMessage(caught)); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => { controller.abort(); streamController.current?.abort(); };
  }, []);

  async function propose(templateName: string) {
    const template = templates[templateName];
    if (!projectId || !template) return;
    setBusy(true); setError(null); setJob(null); setEvents([]);
    try { setPlan(await createExecutionPlan({ project_id: projectId, title: template.title, purpose: template.purpose, commands: [template.command], runner_type: runner })); }
    catch (caught) { setError(errorMessage(caught)); }
    finally { setBusy(false); }
  }

  async function approve() { if (!plan) return; setBusy(true); try { setPlan(await approveExecutionPlan(plan.id)); } catch (caught) { setError(errorMessage(caught)); } finally { setBusy(false); } }
  async function reject() { if (!plan) return; setBusy(true); try { setPlan(await rejectExecutionPlan(plan.id)); } catch (caught) { setError(errorMessage(caught)); } finally { setBusy(false); } }
  async function run() {
    if (!plan) return;
    setBusy(true); setError(null); setEvents([]);
    try {
      const queued = await queueExecution(plan.id, runner); setJob(queued);
      const controller = new AbortController(); streamController.current = controller;
      await streamExecution(queued.id, controller.signal, (event) => setEvents((current) => current.some((item) => item.sequence_number === event.sequence_number) ? current : [...current, event]));
      const completed = await getExecutionJob(queued.id); setJob(completed);
      setHistory(await getExecutionHistory(projectId));
    } catch (caught) { if (!(caught instanceof DOMException && caught.name === "AbortError")) setError(errorMessage(caught)); }
    finally { setBusy(false); streamController.current = null; }
  }
  async function cancel() { if (!job) return; await cancelExecution(job.id); }
  async function stopAll() { streamController.current?.abort(); const result = await stopAllExecution(); setError(result.cancelled_jobs ? `Stop requested for ${result.cancelled_jobs} active job(s).` : "No active jobs required stopping."); }

  if (loading) return <main className="page"><LoadingState label="Loading execution controls" /></main>;
  return <main className="page execution-page">
    <header className="page-header"><div><span className="eyebrow">Controlled execution</span><h1>Run approved development tasks</h1><p>Every command is classified, validated, previewed, approved, isolated, limited, and audited.</p></div><button className="button button--danger" type="button" onClick={() => void stopAll()}>Stop All Operations</button></header>
    {error && <ErrorState message={error} onRetry={() => setError(null)} />}
    <section className="execution-controls" aria-labelledby="new-plan-title"><div><h2 id="new-plan-title">Create an execution proposal</h2><p>Discovery and quick actions create previews only. Nothing runs before approval.</p></div><label>Project<select value={projectId} onChange={(event) => setProjectId(event.target.value)}>{projects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}</select></label><label>Runner<select value={runner} onChange={(event) => setRunner(event.target.value as RunnerType)}>{capabilities.map((capability) => <option key={capability.runner_type} value={capability.runner_type} disabled={!capability.available}>{capability.runner_type}{capability.available ? "" : " (unavailable)"}</option>)}</select></label><div className="execution-actions">{Object.entries(templates).map(([key, template]) => <button className="button button--secondary" type="button" key={key} disabled={busy || !projectId} onClick={() => void propose(key)}>{template.title}</button>)}</div><p className="runner-notice">{capabilities.find((item) => item.runner_type === runner)?.detail ?? "Runner capability unavailable"}</p></section>
    {plan && <ExecutionPlanCard plan={plan} busy={busy} onApprove={() => void approve()} onReject={() => void reject()} onRun={() => void run()} />}
    {job && <ExecutionJobPanel job={job} events={events} onCancel={() => void cancel()} />}
    <section className="execution-history"><h2>Execution history</h2>{history.length ? <ul>{history.slice(0, 10).map((item) => <li key={item.id}><span>{item.status.replaceAll("_", " ")}</span><code>{item.id.slice(0, 8)}</code><time dateTime={item.created_at}>{new Date(item.created_at).toLocaleString()}</time></li>)}</ul> : <p>No commands have been run. Rejected proposals are never queued.</p>}</section>
  </main>;
}

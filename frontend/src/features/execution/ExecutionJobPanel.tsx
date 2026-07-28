import type { ExecutionEvent, ExecutionJob } from "@/shared/types/api";

interface Props {
  job: ExecutionJob;
  events: ExecutionEvent[];
  onCancel: () => void;
}

export function ExecutionJobPanel({ job, events, onCancel }: Props) {
  const active = job.status === "queued" || job.status === "running";
  return <section className="execution-job" aria-labelledby="execution-output-title">
    <header><div><span className="eyebrow">Runner: {job.runner_type}</span><h2 id="execution-output-title">Live execution output</h2></div><span role="status" aria-live="polite">{job.status.replaceAll("_", " ")}</span></header>
    <div className="execution-output" role="log" aria-live="polite" aria-relevant="additions text" tabIndex={0}>
      {events.length === 0 ? <p className="execution-output__empty">Waiting for runner output…</p> : events.map((event) => <pre key={event.sequence_number} className={`execution-output__${event.stream}`}><span aria-hidden="true">{event.sequence_number.toString().padStart(3, "0")}</span> {event.content}</pre>)}
    </div>
    <footer><dl><div><dt>Exit status</dt><dd>{job.exit_code ?? "Pending"}</dd></div><div><dt>Duration</dt><dd>{job.started_at && job.completed_at ? `${new Date(job.completed_at).getTime() - new Date(job.started_at).getTime()} ms` : "In progress"}</dd></div><div><dt>Output</dt><dd>{job.output_truncated ? "Truncated at configured limit" : "Within configured limit"}</dd></div><div><dt>Artifacts</dt><dd>None reported</dd></div></dl>{active && <button className="button button--danger" type="button" onClick={onCancel}>Cancel job</button>}</footer>
  </section>;
}

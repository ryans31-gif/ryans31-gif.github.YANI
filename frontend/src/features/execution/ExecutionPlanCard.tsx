import type { ExecutionPlan } from "@/shared/types/api";

interface Props {
  plan: ExecutionPlan;
  busy: boolean;
  onApprove: () => void;
  onReject: () => void;
  onRun: () => void;
}

export function ExecutionPlanCard({ plan, busy, onApprove, onReject, onRun }: Props) {
  return (
    <article className="execution-plan" aria-labelledby={`plan-${plan.id}`}>
      <header>
        <div><span className="eyebrow">Command preview</span><h2 id={`plan-${plan.id}`}>{plan.title}</h2><p>{plan.purpose}</p></div>
        <span className={`risk-badge risk-badge--${plan.risk_level}`}>Risk: {plan.risk_level}</span>
      </header>
      <dl className="execution-summary">
        <div><dt>Status</dt><dd>{plan.status.replaceAll("_", " ")}</dd></div>
        <div><dt>Network</dt><dd>{plan.network.required ? `Required — ${plan.network.reason ?? "approved hosts only"}` : "Disabled"}</dd></div>
        <div><dt>Timeout</dt><dd>{plan.timeout_seconds}s total</dd></div>
        <div><dt>Limits</dt><dd>{plan.resource_limits.cpu_count} CPU · {plan.resource_limits.memory_mb} MB</dd></div>
      </dl>
      <ol className="command-list">
        {plan.commands.map((command) => <li key={command.id}>
          <div className="command-list__line"><code>{command.executable} {command.arguments.join(" ")}</code><span>{command.risk_level} · {command.category.replaceAll("_", " ")}</span></div>
          <dl><div><dt>Working directory</dt><dd>{command.working_directory}</dd></div><div><dt>Expected output</dt><dd>{command.expected_output}</dd></div><div><dt>Expected changes</dt><dd>{command.expected_changes.length ? command.expected_changes.join(", ") : "None"}</dd></div><div><dt>Network</dt><dd>{command.network.required ? command.network.allowed_hosts.join(", ") : "Off"}</dd></div></dl>
        </li>)}
      </ol>
      <footer>
        {plan.status === "approval_required" && <><button className="button button--primary" type="button" disabled={busy} onClick={onApprove}>Approve plan</button><button className="button button--ghost" type="button" disabled={busy} onClick={onReject}>Reject</button></>}
        {plan.status === "approved" && <button className="button button--primary" type="button" disabled={busy} onClick={onRun}>Queue approved plan</button>}
        <small>Approval is recorded before any command is queued. Critical operations are always denied.</small>
      </footer>
    </article>
  );
}

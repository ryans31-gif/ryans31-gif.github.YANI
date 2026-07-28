import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { ExecutionJobPanel } from "@/features/execution/ExecutionJobPanel";
import { ExecutionPlanCard } from "@/features/execution/ExecutionPlanCard";
import type { ExecutionEvent, ExecutionJob, ExecutionPlan } from "@/shared/types/api";

const plan: ExecutionPlan = {
  id: "plan-1", project_id: "project-1", conversation_id: null, title: "Run tests", purpose: "Verify the service", risk_level: "low", expected_changes: [], network: { required: false, reason: null, allowed_hosts: [], credentials_required: false }, environment_requirements: [], timeout_seconds: 60, resource_limits: { cpu_count: 1, memory_mb: 512, process_count: 128, output_bytes: 1000 }, approval_status: "pending", status: "approval_required", created_at: "2026-07-19T10:00:00Z", expires_at: "2026-07-19T10:30:00Z", updated_at: null,
  commands: [{ id: "command-1", executable: "pytest", arguments: ["-q"], working_directory: "backend", environment_variable_names: [], expected_output: "Test summary", expected_changes: [], timeout_seconds: 60, network: { required: false, reason: null, allowed_hosts: [], credentials_required: false }, risk_level: "low", category: "test", execution_order: 0, stop_plan_on_failure: true, approval_status: "pending", execution_status: "approval_required", exit_code: null, duration_ms: null }],
};

describe("controlled execution UI", () => {
  it("shows the full command preview and explicit decisions", async () => {
    const user = userEvent.setup();
    const onApprove = vi.fn(); const onReject = vi.fn();
    render(<ExecutionPlanCard plan={plan} busy={false} onApprove={onApprove} onReject={onReject} onRun={vi.fn()} />);
    expect(screen.getByText("pytest -q")).toBeInTheDocument();
    const summaryNetwork = screen.getAllByText("Network")[0];
    expect(summaryNetwork).toBeDefined();
    expect(summaryNetwork?.parentElement).toHaveTextContent("Disabled");
    expect(screen.getByText("Expected changes").parentElement).toHaveTextContent("None");
    await user.click(screen.getByRole("button", { name: "Approve plan" }));
    await user.click(screen.getByRole("button", { name: "Reject" }));
    expect(onApprove).toHaveBeenCalledOnce(); expect(onReject).toHaveBeenCalledOnce();
  });

  it("distinguishes output streams and exposes cancellation", async () => {
    const user = userEvent.setup(); const onCancel = vi.fn();
    const job: ExecutionJob = { id: "job-1", plan_id: plan.id, runner_type: "mock", status: "running", queued_at: "2026-07-19T10:00:00Z", started_at: "2026-07-19T10:00:01Z", completed_at: null, cancelled_at: null, exit_code: null, failure_reason: null, output_truncated: false, created_at: "2026-07-19T10:00:00Z", updated_at: null };
    const events: ExecutionEvent[] = [{ job_id: job.id, sequence_number: 1, event: "stdout", stream: "stdout", content: "one passed", created_at: job.created_at }, { job_id: job.id, sequence_number: 2, event: "stderr", stream: "stderr", content: "warning", created_at: job.created_at }];
    render(<ExecutionJobPanel job={job} events={events} onCancel={onCancel} />);
    expect(screen.getByRole("log")).toHaveTextContent("one passed");
    expect(screen.getByRole("log")).toHaveTextContent("warning");
    await user.click(screen.getByRole("button", { name: "Cancel job" }));
    expect(onCancel).toHaveBeenCalledOnce();
  });
});

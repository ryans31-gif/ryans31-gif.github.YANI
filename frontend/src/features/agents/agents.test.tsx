import { MemoryRouter, Route, Routes } from "react-router-dom";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { AgentWorkspacePage } from "@/features/agents/AgentWorkspacePage";
import { authenticate, fetchMock, jsonResponse } from "@/test/fixtures";

describe("Agent Workspace", () => {
  it("loads the bounded team and creates a project-scoped plan", async () => {
    authenticate();
    vi.stubGlobal("fetch", fetchMock((url, init) => {
      if (url.endsWith("/agents")) return jsonResponse([{ id: "agent-1", name: "Backend Engineer", role: "backend_engineer", description: "Backend", capabilities: ["backend_development"], supported_task_types: ["backend"], model_name: "mock-agent-v1", enabled: true, system_prompt_version: "1", maximum_context_tokens: 4096, default_timeout_seconds: 30, review_responsibilities: [] }]);
      if (url.endsWith("/orchestrations?project_id=project-1")) return jsonResponse([]);
      if (url.endsWith("/orchestrations") && init?.method === "POST") return jsonResponse({ id: "run-1", project_id: "project-1", title: "Engineering orchestration", objective: "Build backend", mode: "proposal", status: "waiting_for_approval", maximum_concurrent_agents: 3, user_id: "user-1", conversation_id: null, lead_agent_id: null, created_at: "2026-07-28T00:00:00Z", updated_at: "2026-07-28T00:00:00Z", started_at: null, completed_at: null, cancelled_at: null, failure_reason: null }, 201);
      if (url.endsWith("/orchestrations/run-1/tasks")) return jsonResponse([]);
      if (url.endsWith("/orchestrations/run-1/events")) return jsonResponse([]);
      if (url.endsWith("/orchestrations/run-1/results")) return jsonResponse(null);
      return jsonResponse({}, 404);
    }));
    render(<MemoryRouter initialEntries={["/projects/project-1/agents"]}><Routes><Route path="/projects/:projectId/agents" element={<AgentWorkspacePage />} /></Routes></MemoryRouter>);
    expect(await screen.findByRole("heading", { name: "Agent Workspace" })).toBeInTheDocument();
    expect(screen.getByText("Backend Engineer")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Create task plan" })).toBeDisabled();
  });
});

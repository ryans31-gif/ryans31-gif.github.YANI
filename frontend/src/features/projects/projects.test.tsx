import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { App } from "@/app/App";
import { authenticate, fetchMock, jsonResponse, project, session, visit } from "@/test/fixtures";

function projectFetch(projects: unknown = [project]) {
  return fetchMock((url) => {
    if (url.endsWith("/auth/session")) return jsonResponse(session);
    if (url.endsWith("/projects")) return jsonResponse(projects);
    return jsonResponse({}, 404);
  });
}

describe("projects", () => {
  it("renders the project list and empty state", async () => {
    authenticate();
    visit("/");
    vi.stubGlobal("fetch", projectFetch());
    const { unmount } = render(<App />);
    expect(await screen.findByRole("heading", { name: "Yani Platform" })).toBeInTheDocument();
    expect(screen.getByText("Continue your latest engineering conversation")).toBeInTheDocument();
    unmount();
    vi.stubGlobal("fetch", projectFetch([]));
    render(<App />);
    expect(await screen.findByText("Start your first project")).toBeInTheDocument();
  });

  it("shows loading while project data is pending", async () => {
    authenticate();
    visit("/");
    vi.stubGlobal("fetch", fetchMock((url) => {
      if (url.endsWith("/auth/session")) return jsonResponse(session);
      return new Promise<Response>(() => undefined);
    }));
    render(<App />);
    expect(await screen.findByText("Loading your projects…")).toBeInTheDocument();
  });

  it("validates and creates a project", async () => {
    authenticate();
    visit("/projects/new");
    const user = userEvent.setup();
    vi.stubGlobal("fetch", fetchMock((url, init) => {
      if (url.endsWith("/auth/session")) return jsonResponse(session);
      if (url.endsWith("/projects") && init?.method === "POST") return jsonResponse(project, 201);
      if (url.endsWith(`/projects/${project.id}`)) return jsonResponse(project);
      if (url.endsWith(`/projects/${project.id}/conversations`)) return jsonResponse([]);
      if (url.endsWith("/projects")) return jsonResponse([project]);
      return jsonResponse({}, 404);
    }));
    render(<App />);
    await user.click(await screen.findByRole("button", { name: "Create project" }));
    expect(await screen.findByText("Use at least 2 characters")).toBeInTheDocument();
    await user.type(screen.getByLabelText("Project name"), "Yani Platform");
    await user.type(screen.getByLabelText("Description"), "A professional engineering workspace");
    await user.type(screen.getByLabelText("Problem statement"), "Engineering context is fragmented");
    await user.type(screen.getByLabelText("Intended users"), "Software teams");
    await user.type(screen.getByLabelText("Preferred technology stack"), "React, FastAPI, PostgreSQL");
    await user.click(screen.getByRole("button", { name: "Create project" }));
    expect(await screen.findByRole("heading", { name: "Yani Platform" })).toBeInTheDocument();
  });
});

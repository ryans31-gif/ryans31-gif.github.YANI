import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "@/app/App";
import { authenticate, fetchMock, jsonResponse, session, visit } from "@/test/fixtures";

describe("authentication", () => {
  beforeEach(() => visit("/login"));

  it("validates and submits the login form", async () => {
    const user = userEvent.setup();
    vi.stubGlobal("fetch", fetchMock((url) => {
      if (url.endsWith("/auth/token")) return jsonResponse({ access_token: "issued-token", refresh_token: null, token_type: "bearer", expires_in: 1800 });
      if (url.endsWith("/auth/session")) return jsonResponse(session);
      if (url.endsWith("/projects")) return jsonResponse([]);
      return jsonResponse({}, 404);
    }));
    render(<App />);
    await user.click(await screen.findByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("Enter a valid email address")).toBeInTheDocument();
    await user.type(screen.getByLabelText("Email address"), "engineer@example.test");
    await user.type(screen.getByLabelText("Password"), "correct-horse-battery");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("heading", { name: "Your projects" })).toBeInTheDocument();
    expect(sessionStorage.getItem("yani.session-token")).toBe("issued-token");
  });

  it("protects workspace routes and redirects to login", async () => {
    visit("/projects/new");
    vi.stubGlobal("fetch", vi.fn());
    render(<App />);
    expect(await screen.findByRole("heading", { name: "Sign in to your workspace" })).toBeInTheDocument();
  });

  it("clears an unauthorized restored session", async () => {
    authenticate();
    visit("/");
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse({ detail: "expired" }, 401)));
    render(<App />);
    expect(await screen.findByRole("heading", { name: "Sign in to your workspace" })).toBeInTheDocument();
    expect(sessionStorage.getItem("yani.session-token")).toBeNull();
  });

  it("does not retain a token when session establishment fails", async () => {
    const user = userEvent.setup();
    vi.stubGlobal("fetch", fetchMock((url) => {
      if (url.endsWith("/auth/token")) return jsonResponse({ access_token: "unusable-token", refresh_token: null, token_type: "bearer", expires_in: 1800 });
      if (url.endsWith("/auth/session")) return jsonResponse({ detail: "Session unavailable" }, 503);
      return jsonResponse({}, 404);
    }));
    render(<App />);
    await user.type(await screen.findByLabelText("Email address"), "engineer@example.test");
    await user.type(screen.getByLabelText("Password"), "correct-horse-battery");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Session unavailable");
    expect(sessionStorage.getItem("yani.session-token")).toBeNull();
  });

  it("renders registration and creates a supported account", async () => {
    visit("/register");
    const user = userEvent.setup();
    vi.stubGlobal("fetch", fetchMock((url) => {
      if (url.endsWith("/auth/register")) return jsonResponse({ access_token: "new-token", refresh_token: null, token_type: "bearer", expires_in: 1800 }, 201);
      if (url.endsWith("/auth/session")) return jsonResponse(session);
      if (url.endsWith("/projects")) return jsonResponse([]);
      return jsonResponse({}, 404);
    }));
    render(<App />);
    await user.type(await screen.findByLabelText("Your name"), "Yani Engineer");
    await user.type(screen.getByLabelText("Email address"), "new@example.test");
    await user.type(screen.getByLabelText("Password"), "very-secure-password");
    await user.click(screen.getByRole("button", { name: "Create account" }));
    expect(await screen.findByText("Start your first project")).toBeInTheDocument();
  });
});

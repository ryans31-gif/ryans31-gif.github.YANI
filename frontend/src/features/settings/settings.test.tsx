import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { App } from "@/app/App";
import { authenticate, fetchMock, jsonResponse, session, visit } from "@/test/fixtures";

describe("settings", () => {
  it("allows selection only from backend-reported models", async () => {
    authenticate();
    visit("/settings/models");
    vi.stubGlobal("fetch", fetchMock((url) => {
      if (url.endsWith("/auth/session")) return jsonResponse(session);
      if (url.endsWith("/models")) return jsonResponse([
        { provider: "mock", model: "mock-engineer-v1", enabled: true, supports_streaming: true },
        { provider: "offline", model: "disabled-model", enabled: false, supports_streaming: false },
      ]);
      return jsonResponse({}, 404);
    }));
    const user = userEvent.setup();
    render(<App />);
    const mockModel = await screen.findByRole("radio", { name: /mock-engineer-v1/ });
    expect(mockModel).toHaveAttribute("aria-checked", "true");
    const disabled = screen.getByRole("radio", { name: /disabled-model/ });
    expect(disabled).toBeDisabled();
    await user.click(mockModel);
    expect(localStorage.getItem("yani.interface-settings")).toContain("mock/mock-engineer-v1");
  });
});

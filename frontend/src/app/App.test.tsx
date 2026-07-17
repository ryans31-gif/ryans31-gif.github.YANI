import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { App } from "./App";

describe("App", () => {
  it("renders the application shell and reports API health", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: () => Promise.resolve({ status: "ok" }),
      }),
    );

    render(<App />);

    expect(
      screen.getByRole("heading", { level: 1, name: "Yani AI" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "Ready for the first feature" }),
    ).toBeInTheDocument();
    expect(await screen.findByText("API: ok")).toBeInTheDocument();
  });
});

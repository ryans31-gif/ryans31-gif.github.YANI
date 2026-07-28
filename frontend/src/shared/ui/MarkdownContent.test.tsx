import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { MarkdownContent } from "@/shared/ui/MarkdownContent";

describe("MarkdownContent", () => {
  it("sanitizes unsafe markup and applies safe link attributes", () => {
    Object.assign(navigator, { clipboard: { writeText: vi.fn().mockResolvedValue(undefined) } });
    const { container } = render(<MarkdownContent>{'# Safe\n<script>alert("xss")</script>\n[External](https://example.com)\n```typescript\nconst safe = true;\n```'}</MarkdownContent>);
    expect(screen.getByRole("heading", { name: "Safe" })).toBeInTheDocument();
    expect(container.querySelector("script")).toBeNull();
    expect(screen.getByRole("link", { name: "External" })).toHaveAttribute("rel", "noopener noreferrer");
    expect(screen.getByRole("link", { name: "External" })).toHaveAttribute("target", "_blank");
    expect(screen.getByRole("button", { name: "Copy code" })).toBeInTheDocument();
  });
});

import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { ProposalCard } from "@/features/proposals/ProposalCard";
import type { Proposal } from "@/shared/types/api";

const proposal: Proposal = { id: "p1", title: "Adopt clean boundaries", recommendation: "Keep provider calls isolated.", rationale: "It preserves testability.", assumptions: ["HTTP provider"], alternatives: ["Direct SDK"], tradeoffs: ["More interfaces"], risks: ["Over-abstraction"], requiredDecision: "Choose the boundary.", status: "proposed" };

describe("ProposalCard", () => {
  it("records approval, modification, and rejection decisions", async () => {
    const user = userEvent.setup();
    const onDecision = vi.fn();
    render(<ProposalCard proposal={proposal} onDecision={onDecision} />);
    await user.click(screen.getByRole("button", { name: "✓ Approve" }));
    expect(onDecision).toHaveBeenCalledWith("approved");
    await user.click(screen.getByRole("button", { name: "Modify" }));
    await user.type(screen.getByLabelText("Required change"), "Add a timeout policy");
    await user.click(screen.getByRole("button", { name: "Submit modification" }));
    expect(onDecision).toHaveBeenCalledWith("modified", "Add a timeout policy");
    await user.click(screen.getByRole("button", { name: "Reject" }));
    expect(onDecision).toHaveBeenCalledWith("rejected");
  });
});

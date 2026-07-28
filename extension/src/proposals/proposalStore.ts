import type { ChangeProposal } from "../core/types";

export class ProposalStore {
  private proposals: ChangeProposal[] = [];
  private readonly listeners = new Set<() => void>();

  public list(): readonly ChangeProposal[] {
    return this.proposals;
  }

  public current(): ChangeProposal | undefined {
    return this.proposals[0];
  }

  public add(proposal: ChangeProposal): void {
    this.proposals = [proposal, ...this.proposals.filter((item) => item.proposal_id !== proposal.proposal_id)];
    this.emit();
  }

  public setStatus(proposalId: string, status: ChangeProposal["status"]): ChangeProposal | undefined {
    let changed: ChangeProposal | undefined;
    this.proposals = this.proposals.map((proposal) => {
      if (proposal.proposal_id !== proposalId) {
        return proposal;
      }
      changed = { ...proposal, status };
      return changed;
    });
    this.emit();
    return changed;
  }

  public clear(): void {
    this.proposals = [];
    this.emit();
  }

  public onDidChange(listener: () => void): { dispose(): void } {
    this.listeners.add(listener);
    return { dispose: () => this.listeners.delete(listener) };
  }

  private emit(): void {
    for (const listener of this.listeners) {
      listener();
    }
  }
}

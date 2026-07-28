import { useState } from "react";

import type { Proposal, ProposalStatus } from "@/shared/types/api";

interface Props {
  proposal: Proposal;
  onDecision: (status: Extract<ProposalStatus, "approved" | "modified" | "rejected">, note?: string) => void;
}

export function ProposalCard({ proposal, onDecision }: Props) {
  const [modifying, setModifying] = useState(false);
  const [note, setNote] = useState("");
  return <article className="proposal-card" aria-labelledby={`proposal-${proposal.id}`}><header><div><p className="eyebrow">Approval required</p><h2 id={`proposal-${proposal.id}`}>{proposal.title}</h2></div><span className={`status-badge status-badge--${proposal.status}`}>{proposal.status}</span></header><section><h3>Recommendation</h3><p>{proposal.recommendation}</p></section><details><summary>Review rationale and tradeoffs</summary><h3>Engineering rationale</h3><p>{proposal.rationale}</p><div className="proposal-columns"><div><h3>Assumptions</h3><ul>{proposal.assumptions.map((item) => <li key={item}>{item}</li>)}</ul></div><div><h3>Alternatives</h3><ul>{proposal.alternatives.map((item) => <li key={item}>{item}</li>)}</ul></div><div><h3>Risks</h3><ul>{proposal.risks.map((item) => <li key={item}>{item}</li>)}</ul></div></div></details><p className="decision-prompt"><b>Decision:</b> {proposal.requiredDecision}</p>{modifying && <div className="modify-box"><label htmlFor={`modify-${proposal.id}`}>Required change</label><textarea id={`modify-${proposal.id}`} value={note} onChange={(event) => setNote(event.target.value)} rows={3} /><div><button className="button button--primary" disabled={!note.trim()} type="button" onClick={() => { onDecision("modified", note.trim()); setModifying(false); }}>Submit modification</button><button className="button button--ghost" type="button" onClick={() => setModifying(false)}>Cancel</button></div></div>}<footer><button className="button button--approve" type="button" onClick={() => onDecision("approved")}>✓ Approve</button><button className="button button--secondary" type="button" onClick={() => setModifying(true)}>Modify</button><button className="button button--danger" type="button" onClick={() => onDecision("rejected")}>Reject</button><button className="button button--ghost" type="button" onClick={() => onDecision("modified", "Discuss this proposal before deciding.")}>Discuss</button></footer></article>;
}

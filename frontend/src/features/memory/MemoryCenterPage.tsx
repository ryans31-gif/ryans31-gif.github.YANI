import { useCallback, useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";

import { archiveMemory, confirmMemory, deleteMemory, listMemory, pinMemory, searchMemory } from "@/features/memory/api";
import type { MemoryItem, MemorySearchResponse } from "@/shared/types/api";

export function MemoryCenterPage() {
  const { projectId = "" } = useParams();
  const navigate = useNavigate();
  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [search, setSearch] = useState("");
  const [results, setResults] = useState<MemorySearchResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(() => listMemory(projectId).then(setMemories).catch((reason: Error) => setError(reason.message)), [projectId]);
  useEffect(() => { void refresh(); }, [refresh]);

  async function runSearch() {
    if (!search.trim()) return;
    try { setResults(await searchMemory(projectId, search)); setError(null); } catch (reason) { setError(reason instanceof Error ? reason.message : "Search failed"); }
  }

  async function update(action: (id: string) => Promise<MemoryItem | void>, id: string) {
    try { await action(id); await refresh(); } catch (reason) { setError(reason instanceof Error ? reason.message : "Memory update failed"); }
  }

  return <main className="page memory-center"><header className="page__header"><div><p className="eyebrow">Knowledge system</p><h1>Memory Center</h1><p>Review only the project information you have explicitly approved for reuse.</p></div><button className="button button--ghost" type="button" onClick={() => { void navigate(`/projects/${projectId}`); }}>Back to project</button></header>
    <section className="panel memory-center__search" aria-labelledby="memory-search-heading"><div><h2 id="memory-search-heading">Search authorized memory</h2><p className="muted">Results are project-scoped and include source citations.</p></div><div className="search-row"><label className="sr-only" htmlFor="memory-query">Search memory</label><input id="memory-query" value={search} onChange={(event) => setSearch(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter") void runSearch(); }} placeholder="Search decisions, requirements, or documents" /><button className="button button--primary" type="button" onClick={() => void runSearch()}>Search</button></div>{results && <div className="memory-results" aria-live="polite"><b>{results.selected_count} sources selected</b>{results.citations.map((citation) => <div className="citation" key={`${citation.kind}-${citation.chunk_id ?? citation.source_id}`}><span>{citation.title}</span><small>{citation.relative_path ?? citation.status ?? citation.kind}{citation.start_line ? `:${citation.start_line}` : ""}</small></div>)}</div>}</section>
    {error && <p className="callout callout--danger" role="alert">{error}</p>}
    <section className="panel"><div className="panel__header"><div><h2>Stored project memories</h2><p className="muted">Unconfirmed and stale records remain visible for review.</p></div><span className="badge">{memories.length} records</span></div><div className="memory-list">{memories.length === 0 ? <p className="empty-state">No project memories yet. Explicitly remember an approved decision to create one.</p> : memories.map((memory) => <article className="memory-card" key={memory.id}><div><div className="memory-card__meta"><span className="badge">{memory.memory_type}</span><span className={`status status--${memory.status}`}>{memory.status}</span>{memory.is_pinned && <span aria-label="Pinned">★</span>}</div><h3>{memory.title}</h3><p>{memory.content}</p><small>Source: {memory.source_type} · Confidence {Math.round(memory.confidence * 100)}%</small></div><div className="memory-card__actions"><button className="button button--ghost" type="button" onClick={() => void update(pinMemory, memory.id)}>{memory.is_pinned ? "Unpin" : "Pin"}</button>{memory.requires_confirmation && <button className="button button--primary" type="button" onClick={() => void update(confirmMemory, memory.id)}>Confirm</button>}<button className="button button--ghost" type="button" onClick={() => void update(archiveMemory, memory.id)}>Archive</button><button className="button button--danger" type="button" onClick={() => { if (window.confirm("Delete this memory permanently from retrieval?")) void update(deleteMemory, memory.id); }}>Delete</button></div></article>)}</div></section>
  </main>;
}

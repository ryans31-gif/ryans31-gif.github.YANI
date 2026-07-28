import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";

import { deleteKnowledgeDocument, listKnowledgeDocuments } from "@/features/memory/api";
import type { KnowledgeDocument } from "@/shared/types/api";

export function KnowledgeLibraryPage() {
  const { projectId = "" } = useParams();
  const [documents, setDocuments] = useState<KnowledgeDocument[]>([]);
  const [error, setError] = useState<string | null>(null);
  const refresh = useCallback(() => listKnowledgeDocuments(projectId).then(setDocuments).catch((reason: Error) => setError(reason.message)), [projectId]);
  useEffect(() => { void refresh(); }, [refresh]);
  return <main className="page"><header className="page__header"><div><p className="eyebrow">Approved sources</p><h1>Knowledge Library</h1><p>Indexed project documents, parsers, checksums, and chunk status.</p></div></header>{error && <p className="callout callout--danger" role="alert">{error}</p>}<section className="panel"><div className="panel__header"><h2>Indexed documents</h2><span className="badge">{documents.length}</span></div>{documents.length === 0 ? <p className="empty-state">No documents have been indexed.</p> : <div className="table-wrap"><table><thead><tr><th>Source</th><th>Status</th><th>Parser</th><th>Chunks</th><th>Last indexed</th><th /></tr></thead><tbody>{documents.map((document) => <tr key={document.id}><td><b>{document.filename}</b><small>{document.relative_path}</small></td><td><span className={`status status--${document.status}`}>{document.status}</span></td><td>{document.parser_name ?? "—"}</td><td>{document.chunk_count}</td><td>{document.indexed_at ? new Date(document.indexed_at).toLocaleString() : "—"}</td><td><button className="button button--danger" type="button" onClick={() => { if (window.confirm("Delete this document and all indexed chunks?")) void deleteKnowledgeDocument(document.id).then(refresh); }}>Delete</button></td></tr>)}</tbody></table></div>}</section></main>;
}

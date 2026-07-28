import { useEffect, useMemo, useState } from "react";

import {
  catalogMetadata,
  listPlugins,
  pluginHealth,
  pluginPermissions,
  rollbackPlugin,
  setPluginEnabled,
  uninstallPlugin,
  updatePlugin,
} from "@/features/plugins/api";
import type { PluginRecord } from "@/shared/types/api";

function safeText(value: unknown, fallback = "unknown"): string {
  if (typeof value === "string" || typeof value === "number" || typeof value === "boolean") return String(value);
  return fallback;
}

export function PluginCenterPage() {
  const [plugins, setPlugins] = useState<PluginRecord[]>([]);
  const [query, setQuery] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [selected, setSelected] = useState<PluginRecord | null>(null);
  const [metadataAvailable, setMetadataAvailable] = useState(false);

  async function refresh() {
    try {
      setPlugins(await listPlugins());
      setError(null);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to load plugins");
    }
  }

  useEffect(() => {
    let active = true;
    void Promise.all([listPlugins(), catalogMetadata()]).then(([items]) => {
      if (active) {
        setPlugins(items);
        setMetadataAvailable(true);
      }
    }).catch((reason: unknown) => {
      if (active) {
        setMetadataAvailable(false);
        setError(reason instanceof Error ? reason.message : "Unable to load plugin catalog");
        void refresh();
      }
    });
    return () => { active = false; };
  }, []);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return plugins.filter((plugin) => !needle || `${plugin.name} ${plugin.plugin_id} ${plugin.publisher}`.toLowerCase().includes(needle));
  }, [plugins, query]);

  async function toggle(plugin: PluginRecord) {
    try {
      await setPluginEnabled(plugin.plugin_id, !plugin.enabled);
      await refresh();
      setNotice(`${plugin.name} ${plugin.enabled ? "disabled" : "enabled"}.`);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Plugin state update failed"); }
  }

  async function inspect(plugin: PluginRecord) {
    setSelected(plugin);
    try {
      const [health, permissions] = await Promise.all([pluginHealth(plugin.plugin_id), pluginPermissions(plugin.plugin_id)]);
      setNotice(`Health: ${safeText(health.status)}; ${permissions.length} permission records loaded.`);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Unable to inspect plugin"); }
  }

  async function update(plugin: PluginRecord) {
    const raw = window.prompt("Paste the validated update manifest JSON. New permissions require explicit approval.");
    if (!raw) return;
    try {
      const manifest = JSON.parse(raw) as Record<string, unknown>;
      const result = await updatePlugin(plugin.plugin_id, manifest);
      setNotice(result.message);
      await refresh();
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Plugin update failed"); }
  }

  async function rollback(plugin: PluginRecord) {
    if (!window.confirm(`Rollback ${plugin.name} to its retained verified version?`)) return;
    try { await rollbackPlugin(plugin.plugin_id); await refresh(); setNotice(`${plugin.name} rolled back.`); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Rollback failed"); }
  }

  return <main className="page plugin-center">
    <header className="page__header"><div><p className="eyebrow">Extensibility</p><h1>Plugin Center</h1><p>Review catalog trust, permissions, dependencies, health, updates, and rollback before a capability pack is activated.</p></div></header>
    {error && <p className="callout callout--danger" role="alert">{error}</p>}
    {notice && <p className="callout" role="status">{notice}</p>}
    <section className="panel"><div className="panel__header"><div><h2>Private catalog</h2><p className="muted">{metadataAvailable ? "Signed catalog metadata is available." : "Catalog metadata is unavailable; local lifecycle controls remain visible."}</p></div><span className="badge">{plugins.length} installed</span></div><label className="field"><span>Search installed plugins</span><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Name, publisher, or plugin ID" /></label></section>
    <section className="panel"><div className="plugin-list">
      {filtered.length === 0 ? <p className="empty-state">No matching plugins.</p> : filtered.map((plugin) => <article className="plugin-card" key={plugin.id}><div><div className="plugin-card__meta"><span className="badge">{plugin.status}</span><span className="badge">{plugin.trust_level}</span><span className="status">{plugin.signature_status}</span></div><h3>{plugin.name} <small>v{plugin.version}</small></h3><p>{plugin.publisher} · {plugin.plugin_id}</p><p className="muted">Capabilities: {plugin.capabilities.join(", ") || "none"}</p><p className="muted">Permissions: {plugin.permissions.map((permission) => safeText(permission.capability)).join(", ") || "none"}</p></div><div className="plugin-card__actions"><button className="button button--ghost" type="button" onClick={() => void inspect(plugin)}>Inspect</button><button className="button button--ghost" type="button" onClick={() => void toggle(plugin)}>{plugin.enabled ? "Disable" : "Enable"}</button><button className="button button--ghost" type="button" onClick={() => void update(plugin)}>Update</button><button className="button button--ghost" type="button" onClick={() => void rollback(plugin)}>Rollback</button><button className="button button--danger" type="button" onClick={() => { if (window.confirm(`Uninstall ${plugin.name}? Plugin data will be retained.`)) void uninstallPlugin(plugin.plugin_id).then(refresh).catch((reason) => setError(reason instanceof Error ? reason.message : "Uninstall failed")); }}>Uninstall</button></div></article>)}
    </div></section>
    {selected && <section className="panel" aria-label="Selected plugin detail"><div className="panel__header"><h2>{selected.name}</h2><button className="button button--ghost" type="button" onClick={() => setSelected(null)}>Close</button></div><p><strong>Publisher:</strong> {selected.publisher}</p><p><strong>Trust:</strong> {selected.trust_level}; <strong>Signature:</strong> {selected.signature_status}</p><p className="muted">Verification failures block activation. Permission grants are core-owned and can be revoked independently.</p></section>}
  </main>;
}

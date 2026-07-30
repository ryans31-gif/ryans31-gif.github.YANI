import { NavLink, Outlet } from "react-router-dom";

import { useAuth } from "@/features/auth/AuthProvider";
import { useSettings } from "@/features/settings/SettingsProvider";

const links = [
  { to: "/", label: "Projects", icon: "▦", end: true },
  { to: "/projects/new", label: "New project", icon: "+", end: false },
  { to: "/execution", label: "Execution", icon: "▶", end: true },
  { to: "/operations", label: "Operations", icon: "⌁", end: true },
  { to: "/memory", label: "Memory", icon: "✦", end: false },
  { to: "/agents", label: "Agents", icon: "◎", end: false },
  { to: "/plugins", label: "Plugins", icon: "⬡", end: true },
  { to: "/settings/models", label: "Models", icon: "◇", end: false },
  { to: "/settings", label: "Settings", icon: "⚙", end: true },
] as const;

export function AppShell() {
  const { session, logout } = useAuth();
  const { settings, updateSettings } = useSettings();
  return (
    <div className={`shell ${settings.navigationCollapsed ? "shell--collapsed" : ""}`}>
      <aside className="sidebar" aria-label="Primary navigation">
        <div className="sidebar__top"><NavLink className="brand" to="/"><span>Y</span><b>Yani AI</b></NavLink><button className="icon-button" type="button" aria-label="Collapse navigation" onClick={() => updateSettings({ navigationCollapsed: !settings.navigationCollapsed })}>‹</button></div>
        <nav aria-label="Workspace sections">{links.map((link) => <NavLink key={link.to} to={link.to} end={link.end}><span aria-hidden="true">{link.icon}</span><b>{link.label}</b></NavLink>)}</nav>
        <div className="sidebar__account"><div className="avatar">{session?.subject.slice(0, 2).toUpperCase()}</div><div><b>Engineering workspace</b><small>Authenticated member</small></div><button className="icon-button" aria-label="Sign out" type="button" onClick={() => void logout()}>↪</button></div>
      </aside>
      <div className="shell__content"><Outlet /></div>
    </div>
  );
}

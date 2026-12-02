import { NavLink, Outlet, useLocation } from "react-router-dom";
import { APP_PAGES, groupPages, navLinkEnd } from "@/lib/pages";
import { useApiHealth } from "@/lib/useApiHealth";
import { useConnectivity } from "@/lib/useConnectivity";

const groups = groupPages();

export function AppShell() {
  const location = useLocation();
  const health = useApiHealth();
  const net = useConnectivity();
  const current =
    APP_PAGES.find((p) => p.path === location.pathname) ??
    APP_PAGES.find((p) => p.path === "/");

  return (
    <div className="app-shell">
      <aside className="sidebar" aria-label="Primary">
        <div className="brand">
          <span className="brand-mark">AVSP</span>
          <span className="brand-name">AI Video Studio Pro</span>
          <span className="brand-sub">Offline-first · online when available</span>
        </div>
        {Object.entries(groups).map(([group, pages]) => (
          <div className="nav-group" key={group}>
            <div className="nav-group-label">{group}</div>
            {pages.map((page) => (
              <NavLink
                key={page.id}
                to={page.path}
                end={navLinkEnd(page.path)}
                className={({ isActive }) =>
                  isActive ? "nav-link active" : "nav-link"
                }
              >
                <span>{page.label}</span>
                {page.status === "not-implemented" ? (
                  <span className="nav-badge">Soon</span>
                ) : null}
              </NavLink>
            ))}
          </div>
        ))}
      </aside>
      <div className="content">
        <header className="topbar">
          <div>
            <h1>{current?.label ?? "Studio"}</h1>
            <p>{current?.description}</p>
          </div>
          <div className="status-row" aria-live="polite">
            <div
              className="status-pill"
              title={health.error ?? "Local API on 127.0.0.1:8787"}
            >
              <span
                className={`status-dot ${
                  health.status === "ok"
                    ? "ok"
                    : health.status === "error"
                      ? "err"
                      : ""
                }`}
              />
              {health.status === "ok"
                ? `API v${health.version}`
                : health.status === "loading"
                  ? "Connecting…"
                  : "API offline"}
            </div>
            <div
              className="status-pill"
              title={
                net.message ??
                "Internet reachability for optional cloud features (local edit never needs this)"
              }
            >
              <span
                className={`status-dot ${
                  net.status === "online"
                    ? "ok"
                    : net.status === "offline" || net.status === "unknown"
                      ? "warn"
                      : ""
                }`}
              />
              {net.status === "online"
                ? "Online"
                : net.status === "offline"
                  ? "Offline"
                  : net.status === "loading"
                    ? "Net…"
                    : "Net ?"}
            </div>
          </div>
        </header>
        <main className="page">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

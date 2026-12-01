import { Link } from "react-router-dom";
import { APP_PAGES } from "@/lib/pages";
import { useApiHealth } from "@/lib/useApiHealth";

export function HomePage() {
  const health = useApiHealth();
  const implemented = APP_PAGES.filter((p) => p.status === "shell").length;
  const pending = APP_PAGES.length - implemented;

  return (
    <>
      <div className="panel">
        <h2>Welcome to AI Video Studio Pro</h2>
        <p>
          Phase 1 foundation: desktop shell, local FastAPI, SQLite bootstrap, and
          routed navigation for all {APP_PAGES.length} product pages. Media
          import and Auto Edit arrive in Phase 2+.
        </p>
        <ul className="list-plain">
          <li>
            Local API:{" "}
            {health.status === "ok"
              ? `online (v${health.version})`
              : health.status === "loading"
                ? "checking…"
                : "offline — start with scripts/dev-api.sh"}
          </li>
          <li>
            Interactive shells ready: {implemented} · stubbed pages: {pending}
          </li>
          <li>Windows packaging is deferred to Phase 8 (Linux cloud limitation).</li>
        </ul>
      </div>
      <div className="grid-2" style={{ marginTop: "1rem" }}>
        <div className="panel">
          <h2>Start here</h2>
          <p className="muted">
            Open Settings to inspect CPU, RAM, disk, GPU, and FFmpeg via{" "}
            <span className="mono">/hardware</span>.
          </p>
          <p style={{ marginTop: "0.85rem" }}>
            <Link to="/settings" className="nav-link active" style={{ display: "inline-flex" }}>
              Open Settings / Hardware
            </Link>
          </p>
        </div>
        <div className="panel">
          <h2>Coming next</h2>
          <p className="muted">
            Phase 2 focuses on media import, metadata/proxies, scene detection,
            transcription, and a working MP4 export path.
          </p>
        </div>
      </div>
    </>
  );
}

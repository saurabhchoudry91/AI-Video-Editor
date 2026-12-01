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
          Phase 8 deliverables: automated QA reports, publication text drafts
          (never auto-publish), cache diagnostics, and Windows packaging config —
          on top of Phases 1–7.
        </p>
        <ul className="list-plain">
          <li>
            Local API:{" "}
            {health.status === "ok"
              ? `online (v${health.version}, schema ok)`
              : health.status === "loading"
                ? "checking…"
                : "offline — start with scripts/dev-api.sh"}
          </li>
          <li>
            Interactive pages: {implemented} · still stubbed: {pending}
          </li>
        </ul>
      </div>
      <div className="grid-2" style={{ marginTop: "1rem" }}>
        <div className="panel">
          <h2>Phase 8 workflow</h2>
          <p className="muted">Export → QA report → publish drafts → package on Windows.</p>
          <div className="btn-row" style={{ marginTop: "0.85rem" }}>
            <Link to="/qa" className="btn primary">
              QA Review
            </Link>
            <Link to="/export" className="btn">
              Export
            </Link>
            <Link to="/settings" className="btn">
              Diagnostics
            </Link>
            <Link to="/motorsport" className="btn">
              Motorsport
            </Link>
          </div>
        </div>
        <div className="panel">
          <h2>Packaging note</h2>
          <p className="muted">
            Windows NSIS config ships in-repo. A signed .exe is not produced on this
            Linux host — build on Windows / CI via{" "}
            <span className="mono">scripts/package-windows.*</span>.
          </p>
        </div>
      </div>
    </>
  );
}

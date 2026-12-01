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
          Phase 4 AI Director is live: structured EDL plans, presets, offline
          rule-based orchestration, and chat patches with undo/redo — on top of
          Phases 1–3.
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
          <h2>Phase 4 workflow</h2>
          <p className="muted">Import → AI Director plan → chat refine → materialize/render.</p>
          <div className="btn-row" style={{ marginTop: "0.85rem" }}>
            <Link to="/ai-director" className="btn primary">
              AI Director
            </Link>
            <Link to="/auto-edit" className="btn">
              Auto Edit
            </Link>
            <Link to="/settings" className="btn">
              Providers
            </Link>
            <Link to="/import" className="btn">
              Import
            </Link>
          </div>
        </div>
        <div className="panel">
          <h2>Coming next</h2>
          <p className="muted">
            Phase 5: motion graphics depth, music sync, advanced transitions.
          </p>
        </div>
      </div>
    </>
  );
}

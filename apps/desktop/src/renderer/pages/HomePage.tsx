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
          Phase 6 timeline &amp; B-roll is live: multitrack editor with undo/redo,
          reference style profiles, project-only B-roll recommendations, and
          subject tracking hooks — on top of Phases 1–5.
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
          <h2>Phase 6 workflow</h2>
          <p className="muted">
            Reference profile → Timeline edit → B-roll recommend → tracking stubs.
          </p>
          <div className="btn-row" style={{ marginTop: "0.85rem" }}>
            <Link to="/timeline" className="btn primary">
              Timeline
            </Link>
            <Link to="/analysis" className="btn">
              Reference
            </Link>
            <Link to="/broll" className="btn">
              B-Roll
            </Link>
            <Link to="/ai-director" className="btn">
              AI Director
            </Link>
          </div>
        </div>
        <div className="panel">
          <h2>Coming next</h2>
          <p className="muted">
            Phase 7+: Remotion enablement, live cloud providers, packaging.
          </p>
        </div>
      </div>
    </>
  );
}

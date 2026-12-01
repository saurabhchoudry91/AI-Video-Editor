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
          Phase 7 motorsport mode is live: camera-tagged highlights, multicam
          sync heuristics, frame-rate slow-mo, and user-telemetry overlays only —
          on top of Phases 1–6.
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
          <h2>Phase 7 workflow</h2>
          <p className="muted">
            Tag cameras → import telemetry → motorsport plan → multicam sync.
          </p>
          <div className="btn-row" style={{ marginTop: "0.85rem" }}>
            <Link to="/motorsport" className="btn primary">
              Motorsport
            </Link>
            <Link to="/multicam" className="btn">
              Multicam
            </Link>
            <Link to="/timeline" className="btn">
              Timeline
            </Link>
            <Link to="/audio" className="btn">
              Music
            </Link>
          </div>
        </div>
        <div className="panel">
          <h2>Coming next</h2>
          <p className="muted">
            Phase 8: Windows packaging / polish. Remotion enablement remains
            optional.
          </p>
        </div>
      </div>
    </>
  );
}

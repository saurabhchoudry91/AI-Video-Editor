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
          Phase 2 media pipeline is live: import → FFprobe metadata → proxy /
          scene detect / transcription jobs → real MP4 export. Auto Edit polish
          arrives in Phase 3.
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
          <h2>Phase 2 workflow</h2>
          <p className="muted">Create a project, import media, then export an MP4.</p>
          <div className="btn-row" style={{ marginTop: "0.85rem" }}>
            <Link to="/projects/new" className="btn primary">
              New project
            </Link>
            <Link to="/import" className="btn">
              Import
            </Link>
            <Link to="/media" className="btn">
              Media Library
            </Link>
            <Link to="/export" className="btn">
              Export
            </Link>
          </div>
        </div>
        <div className="panel">
          <h2>Coming next</h2>
          <p className="muted">
            Phase 3: Auto Edit basics, captions, transitions, audio mix, and
            colour correction on top of this pipeline.
          </p>
        </div>
      </div>
    </>
  );
}

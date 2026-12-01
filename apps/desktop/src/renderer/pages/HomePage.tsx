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
          Phase 5 graphics &amp; music is live: ASS motion previews, user-owned
          music with licence attestation, sparse SFX, and restrained advanced
          transitions — on top of Phases 1–4.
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
          <h2>Phase 5 workflow</h2>
          <p className="muted">
            Music/SFX → Motion Graphics preview → Transitions beat-sync → Director /
            Auto Edit.
          </p>
          <div className="btn-row" style={{ marginTop: "0.85rem" }}>
            <Link to="/audio" className="btn primary">
              Music / SFX
            </Link>
            <Link to="/motion-graphics" className="btn">
              Motion Graphics
            </Link>
            <Link to="/transitions" className="btn">
              Transitions
            </Link>
            <Link to="/ai-director" className="btn">
              AI Director
            </Link>
          </div>
        </div>
        <div className="panel">
          <h2>Coming next</h2>
          <p className="muted">
            Phase 6+: Remotion render enablement, live cloud providers, timeline
            UI, B-roll intelligence.
          </p>
        </div>
      </div>
    </>
  );
}

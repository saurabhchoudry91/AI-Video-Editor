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
          Phase 3 Auto Edit is live on top of the Phase 2 media pipeline: silence-aware
          cuts, captions, colour presets, loudness targets, and real rendered MP4s.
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
          <h2>Phase 3 workflow</h2>
          <p className="muted">Import → Auto Edit → Captions/Colour → Render MP4.</p>
          <div className="btn-row" style={{ marginTop: "0.85rem" }}>
            <Link to="/auto-edit" className="btn primary">
              Auto Edit
            </Link>
            <Link to="/captions" className="btn">
              Captions
            </Link>
            <Link to="/color" className="btn">
              Colour
            </Link>
            <Link to="/import" className="btn">
              Import
            </Link>
          </div>
        </div>
        <div className="panel">
          <h2>Coming next</h2>
          <p className="muted">
            Phase 4: AI Director, EDL JSON presets, and natural-language edit chat.
          </p>
        </div>
      </div>
    </>
  );
}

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
          End-to-end local studio: import → analyze → Auto Edit / AI Director →
          preview → export → QA → publish drafts. Signed Windows installer remains
          a Windows/CI blocker.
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
            Internet: optional — when online, cloud stubs can be consent-gated;
            create project / local edit never need the network.
          </li>
          <li>
            Interactive pages: {implemented}
            {pending > 0 ? ` · still stubbed: ${pending}` : " · no full-page stubs"}
          </li>
        </ul>
      </div>
      <div className="grid-2" style={{ marginTop: "1rem" }}>
        <div className="panel">
          <h2>Phase 8 workflow</h2>
          <p className="muted">Export → QA report → publish drafts → package on Windows.</p>
          <div className="btn-row" style={{ marginTop: "0.85rem" }}>
            <Link to="/projects" className="btn primary">
              Projects
            </Link>
            <Link to="/preview" className="btn">
              Preview
            </Link>
            <Link to="/qa" className="btn">
              QA Review
            </Link>
            <Link to="/export" className="btn">
              Export
            </Link>
            <Link to="/settings" className="btn">
              Diagnostics
            </Link>
          </div>
        </div>
        <div className="panel">
          <h2>Packaging note</h2>
          <p className="muted">
            Windows NSIS + GitHub Actions <span className="mono">windows-latest</span>{" "}
            workflow ship in-repo. Download the CI artifact after the workflow
            succeeds — a signed .exe is not claimed unless CSC secrets were set.
            See Settings → First-launch diagnostics after install.
          </p>
        </div>
      </div>
    </>
  );
}

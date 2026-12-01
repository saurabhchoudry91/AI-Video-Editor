import { Link } from "react-router-dom";

export function AnalysisPage() {
  return (
    <div className="panel">
      <h2>Analysis</h2>
      <p className="muted">
        Scene detection is available from the Media Library (PySceneDetect with
        FFmpeg fallback). Dedicated analysis dashboards arrive in a later phase.
      </p>
      <div className="stub-note" role="status">
        Partial — use <Link to="/media">Media Library → Scenes</Link> to run real
        scene detection jobs. Quality-score UI is not implemented yet.
      </div>
    </div>
  );
}

import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  getActiveProjectId,
  listExports,
  listProjects,
  listPublishPackages,
  listQaReports,
  preparePublish,
  runQa,
  setActiveProjectId,
  type ExportRecord,
  type Project,
} from "@/lib/api";

export function QaPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState(getActiveProjectId() ?? "");
  const [exports, setExports] = useState<ExportRecord[]>([]);
  const [exportId, setExportId] = useState("");
  const [mediaPath, setMediaPath] = useState("");
  const [reports, setReports] = useState<Array<Record<string, unknown>>>([]);
  const [packages, setPackages] = useState<Array<Record<string, unknown>>>([]);
  const [platform, setPlatform] = useState("youtube");
  const [log, setLog] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    void listProjects().then((list) => {
      setProjects(list);
      const active = getActiveProjectId() ?? list[0]?.id ?? "";
      if (active) {
        setProjectId(active);
        setActiveProjectId(active);
      }
    });
  }, []);

  useEffect(() => {
    if (!projectId) return;
    void listExports(projectId).then((ex) => {
      setExports(ex);
      const done = ex.find((e) => e.status === "completed");
      if (done) setExportId(done.id);
    });
    void listQaReports(projectId).then(setReports);
    void listPublishPackages(projectId).then(setPackages);
  }, [projectId]);

  async function onQa() {
    if (!projectId) return;
    setBusy(true);
    setLog(null);
    try {
      const result = await runQa(projectId, {
        export_id: exportId || undefined,
        media_path: mediaPath || undefined,
        auto_fix: true,
      });
      setLog(
        String(result.summary ?? "") +
          "\n\n" +
          JSON.stringify(result.report, null, 2),
      );
      setReports(await listQaReports(projectId));
    } catch (err) {
      setLog(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  async function onPublish() {
    if (!projectId) return;
    setBusy(true);
    try {
      const result = await preparePublish(projectId, {
        export_id: exportId || undefined,
        platform,
        include_hashtags: true,
      });
      setLog(
        `Publish drafts written (auto_publish=${String(result.auto_publish)}):\n` +
          JSON.stringify(result.files, null, 2),
      );
      setPackages(await listPublishPackages(projectId));
    } catch (err) {
      setLog(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="panel">
      <h2>QA Review &amp; Publication Assistant</h2>
      <p className="muted">
        Automated checks on rendered outputs (decode, black/freeze samples, audio,
        loudness, A/V drift heuristic, geometry, captions when present,
        licence gaps). Creative issues are flagged, not auto-fixed. Publication
        assistant writes text drafts only — never auto-publishes.
      </p>

      <div className="form-stack" style={{ marginTop: "1rem" }}>
        <label>
          Project
          <select
            value={projectId}
            onChange={(e) => {
              setProjectId(e.target.value);
              setActiveProjectId(e.target.value);
            }}
          >
            <option value="">Select…</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Export
          <select value={exportId} onChange={(e) => setExportId(e.target.value)}>
            <option value="">Latest / none</option>
            {exports.map((e) => (
              <option key={e.id} value={e.id}>
                {e.id} ({e.status})
              </option>
            ))}
          </select>
        </label>
        <label>
          Or media path
          <input
            value={mediaPath}
            onChange={(e) => setMediaPath(e.target.value)}
            placeholder="/path/to/render.mp4"
          />
        </label>
        <label>
          Publish platform
          <select value={platform} onChange={(e) => setPlatform(e.target.value)}>
            <option value="youtube">youtube</option>
            <option value="youtube_shorts">youtube_shorts</option>
            <option value="instagram_reels">instagram_reels</option>
          </select>
        </label>
      </div>

      <div className="btn-row" style={{ marginTop: "0.85rem" }}>
        <button
          type="button"
          className="btn primary"
          disabled={!projectId || busy}
          onClick={() => void onQa()}
        >
          Run QA
        </button>
        <button
          type="button"
          className="btn"
          disabled={!projectId || busy}
          onClick={() => void onPublish()}
        >
          Prepare publish drafts
        </button>
        <Link to="/export" className="btn">
          Export
        </Link>
        <Link to="/settings" className="btn">
          Diagnostics
        </Link>
      </div>

      <h3 style={{ marginTop: "1.1rem" }}>Recent QA reports</h3>
      <ul className="list-plain">
        {reports.map((r) => (
          <li key={String(r.id)}>
            <strong>{String(r.status)}</strong> — {String(r.media_path)}
          </li>
        ))}
        {!reports.length ? <li className="muted">No QA reports yet.</li> : null}
      </ul>

      <h3 style={{ marginTop: "1rem" }}>Publish packages</h3>
      <ul className="list-plain">
        {packages.map((p) => (
          <li key={String(p.id)} className="mono">
            {String(p.output_dir)}
          </li>
        ))}
        {!packages.length ? <li className="muted">No publish drafts yet.</li> : null}
      </ul>

      {log ? <pre className="log-block">{log}</pre> : null}
    </div>
  );
}

import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  getActiveProjectId,
  getJob,
  listAssets,
  listExports,
  listProjects,
  setActiveProjectId,
  startExport,
  type Asset,
  type ExportRecord,
  type Project,
} from "@/lib/api";

export function ExportPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState(getActiveProjectId() ?? "");
  const [assets, setAssets] = useState<Asset[]>([]);
  const [exports, setExports] = useState<ExportRecord[]>([]);
  const [selected, setSelected] = useState<Record<string, boolean>>({});
  const [status, setStatus] = useState<string | null>(null);

  const refresh = useCallback(async (pid: string) => {
    if (!pid) return;
    const [a, e] = await Promise.all([listAssets(pid), listExports(pid)]);
    setAssets(a.filter((x) => x.kind === "video"));
    setExports(e);
  }, []);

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
    void refresh(projectId).catch((err) => setStatus(String(err)));
  }, [projectId, refresh]);

  async function onExport() {
    if (!projectId) return;
    const ids = assets.filter((a) => selected[a.id]).map((a) => a.id);
    setStatus("Starting export…");
    try {
      const result = await startExport(
        projectId,
        ids.length ? ids : undefined,
      );
      if (result.job) {
        setStatus(`Job ${result.job.id} queued (${result.job.status})`);
        // Poll briefly for UX
        for (let i = 0; i < 40; i += 1) {
          await new Promise((r) => setTimeout(r, 500));
          const { job } = await getJob(result.job.id);
          setStatus(`Job ${job.id}: ${job.status} ${(job.progress * 100).toFixed(0)}% — ${job.message ?? ""}`);
          if (["completed", "failed", "cancelled"].includes(job.status)) break;
        }
      }
      await refresh(projectId);
    } catch (err) {
      setStatus(err instanceof Error ? err.message : String(err));
    }
  }

  return (
    <>
      <div className="panel">
        <h2>Export</h2>
        <p className="muted">
          Produce a real playable MP4 via FFmpeg from imported clip(s). Concat /
          single-clip remux paths are live. For graded Auto Edit / Director
          renders, use those pages then open Preview / QA.
        </p>
        <div className="form-stack">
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
          {!assets.length ? (
            <p className="muted">
              No video assets. <Link to="/import">Import media</Link> first.
            </p>
          ) : (
            <div className="check-list">
              {assets.map((a) => (
                <label key={a.id} className="check-row">
                  <input
                    type="checkbox"
                    checked={!!selected[a.id]}
                    onChange={(e) =>
                      setSelected((s) => ({ ...s, [a.id]: e.target.checked }))
                    }
                  />
                  <span>
                    {a.filename ?? a.path}
                    <span className="muted mono">
                      {" "}
                      {a.width}×{a.height}
                    </span>
                  </span>
                </label>
              ))}
              <p className="muted">Leave all unchecked to export every video in order.</p>
            </div>
          )}
          <div className="btn-row">
            <button
              type="button"
              className="btn primary"
              disabled={!projectId || !assets.length}
              onClick={() => void onExport()}
            >
              Export MP4
            </button>
            <Link className="btn" to="/preview">
              Preview
            </Link>
            <Link className="btn" to="/qa">
              QA Review
            </Link>
          </div>
          {status ? <pre className="log-block">{status}</pre> : null}
        </div>
      </div>

      <div className="panel">
        <h2>Recent exports</h2>
        {!exports.length ? (
          <p className="muted">None yet.</p>
        ) : (
          <table className="data-table">
            <thead>
              <tr>
                <th>Status</th>
                <th>Output</th>
                <th>Message</th>
              </tr>
            </thead>
            <tbody>
              {exports.map((e) => (
                <tr key={e.id}>
                  <td>{e.status}</td>
                  <td className="mono">{e.output_path}</td>
                  <td>{e.message}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </>
  );
}

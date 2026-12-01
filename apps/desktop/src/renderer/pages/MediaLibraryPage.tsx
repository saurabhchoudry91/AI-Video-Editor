import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  enqueueProxy,
  enqueueScenes,
  enqueueTranscribe,
  getActiveProjectId,
  listAssets,
  listProjects,
  setActiveProjectId,
  transcriptionStatus,
  type Asset,
  type Project,
} from "@/lib/api";

export function MediaLibraryPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState(getActiveProjectId() ?? "");
  const [assets, setAssets] = useState<Asset[]>([]);
  const [message, setMessage] = useState<string | null>(null);
  const [txAvailable, setTxAvailable] = useState<boolean | null>(null);
  const [txMessage, setTxMessage] = useState<string | null>(null);

  const refresh = useCallback(async (pid: string) => {
    if (!pid) {
      setAssets([]);
      return;
    }
    const list = await listAssets(pid);
    setAssets(list);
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
    void transcriptionStatus()
      .then((s) => {
        setTxAvailable(s.available);
        setTxMessage(s.message);
      })
      .catch(() => setTxAvailable(false));
  }, []);

  useEffect(() => {
    void refresh(projectId).catch((err) => setMessage(String(err)));
  }, [projectId, refresh]);

  async function runAction(
    label: string,
    fn: () => Promise<unknown>,
  ): Promise<void> {
    setMessage(`${label}…`);
    try {
      await fn();
      setMessage(`${label} queued. Check job progress via API /jobs.`);
      await refresh(projectId);
    } catch (err) {
      setMessage(err instanceof Error ? err.message : String(err));
    }
  }

  return (
    <>
      <div className="panel">
        <h2>Media Library</h2>
        <p className="muted">
          Inspect imported assets, kick off proxy / scene detect / transcription
          jobs. Original files are never modified.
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
          <div className="btn-row">
            <Link className="btn" to="/import">
              Import media
            </Link>
            <Link className="btn" to="/export">
              Export
            </Link>
            <button type="button" className="btn" onClick={() => void refresh(projectId)}>
              Refresh
            </button>
          </div>
        </div>
        {txAvailable === false ? (
          <div className="stub-note" role="status">
            Transcription: Not available
            {txMessage ? ` — ${txMessage}` : ""}
          </div>
        ) : null}
        {message ? <p className="muted">{message}</p> : null}
      </div>

      <div className="panel">
        {!assets.length ? (
          <p className="muted">No assets in this project yet.</p>
        ) : (
          <table className="data-table">
            <thead>
              <tr>
                <th>File</th>
                <th>Kind</th>
                <th>Meta</th>
                <th>Proxy</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {assets.map((a) => (
                <tr key={a.id}>
                  <td>
                    <div>{a.filename ?? a.path}</div>
                    <div className="mono muted">{a.id}</div>
                  </td>
                  <td>{a.kind}</td>
                  <td className="mono">
                    {a.width && a.height ? `${a.width}×${a.height}` : "—"}
                    {a.fps ? ` @ ${a.fps.toFixed?.(2) ?? a.fps}` : ""}
                    {a.duration_ms != null ? ` · ${a.duration_ms}ms` : ""}
                    <div>
                      {[a.codec_video, a.codec_audio].filter(Boolean).join(" / ") || "—"}
                    </div>
                  </td>
                  <td>{a.proxy_status ?? "none"}</td>
                  <td>
                    <div className="btn-row wrap">
                      {a.kind === "video" ? (
                        <>
                          <button
                            type="button"
                            className="btn small"
                            onClick={() =>
                              void runAction("Proxy", () => enqueueProxy(a.id))
                            }
                          >
                            Proxy
                          </button>
                          <button
                            type="button"
                            className="btn small"
                            onClick={() =>
                              void runAction("Scenes", () => enqueueScenes(a.id))
                            }
                          >
                            Scenes
                          </button>
                        </>
                      ) : null}
                      {a.kind === "video" || a.kind === "audio" ? (
                        <button
                          type="button"
                          className="btn small"
                          disabled={txAvailable === false}
                          onClick={() =>
                            void runAction("Transcribe", () =>
                              enqueueTranscribe(a.id),
                            )
                          }
                        >
                          Transcribe
                        </button>
                      ) : null}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </>
  );
}

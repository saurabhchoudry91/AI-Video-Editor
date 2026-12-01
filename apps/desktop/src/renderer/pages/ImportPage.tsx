import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  getActiveProjectId,
  importPaths,
  listProjects,
  setActiveProjectId,
  type Project,
} from "@/lib/api";

export function ImportPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState(getActiveProjectId() ?? "");
  const [manualPaths, setManualPaths] = useState("");
  const [log, setLog] = useState<string>("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    void listProjects()
      .then((list) => {
        setProjects(list);
        if (!projectId && list[0]) {
          setProjectId(list[0].id);
          setActiveProjectId(list[0].id);
        }
      })
      .catch((err) => setLog(String(err)));
  }, [projectId]);

  async function runImport(paths: string[]) {
    if (!projectId) {
      setLog("Create or select a project first.");
      return;
    }
    if (!paths.length) {
      setLog("No paths selected.");
      return;
    }
    setBusy(true);
    setLog("Importing…");
    try {
      setActiveProjectId(projectId);
      const result = await importPaths(projectId, paths);
      const lines = [
        `Imported ${result.imported.length} file(s).`,
        ...result.imported.map(
          (a) =>
            `• ${a.filename ?? a.path} (${a.kind}` +
            (a.width && a.height ? ` ${a.width}×${a.height}` : "") +
            (a.duration_ms ? ` ${a.duration_ms}ms` : "") +
            ")",
        ),
        ...result.errors.map((e) => `! ${e.path}: ${e.error}`),
      ];
      setLog(lines.join("\n"));
    } catch (err) {
      setLog(err instanceof Error ? err.message : "Import failed");
    } finally {
      setBusy(false);
    }
  }

  async function pickFiles() {
    if (window.avsp?.openMediaFiles) {
      const paths = await window.avsp.openMediaFiles();
      await runImport(paths);
    } else {
      setLog(
        "File picker requires the Electron shell. Paste absolute paths below (one per line).",
      );
    }
  }

  return (
    <>
      <div className="panel">
        <h2>Import media</h2>
        <p className="muted">
          Registers video/audio/image paths without modifying originals. Metadata
          is extracted with FFprobe.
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
          {!projects.length ? (
            <p className="muted">
              No projects yet. <Link to="/projects/new">Create one</Link>.
            </p>
          ) : null}
          <div className="btn-row">
            <button type="button" className="btn primary" disabled={busy} onClick={() => void pickFiles()}>
              Browse files…
            </button>
          </div>
          <label>
            Or paste absolute paths (one per line)
            <textarea
              rows={4}
              value={manualPaths}
              onChange={(e) => setManualPaths(e.target.value)}
              placeholder="/path/to/clip.mp4"
            />
          </label>
          <div className="btn-row">
            <button
              type="button"
              className="btn"
              disabled={busy}
              onClick={() =>
                void runImport(
                  manualPaths
                    .split("\n")
                    .map((s) => s.trim())
                    .filter(Boolean),
                )
              }
            >
              Import paths
            </button>
            <Link className="btn" to="/media">
              Open Media Library
            </Link>
          </div>
        </div>
      </div>
      {log ? (
        <div className="panel">
          <h2>Result</h2>
          <pre className="log-block">{log}</pre>
        </div>
      ) : null}
    </>
  );
}

import { FormEvent, useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  getActiveProjectId,
  listProjects,
  setActiveProjectId,
  updateProject,
  type Project,
} from "@/lib/api";

type ProjectRow = Project & {
  asset_count?: number;
  video_count?: number;
  export_count?: number;
};

export function ProjectsPage() {
  const [projects, setProjects] = useState<ProjectRow[]>([]);
  const [activeId, setActiveId] = useState(getActiveProjectId() ?? "");
  const [renameId, setRenameId] = useState<string | null>(null);
  const [renameValue, setRenameValue] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const refresh = useCallback(async () => {
    const list = (await listProjects()) as ProjectRow[];
    setProjects(list);
    const active = getActiveProjectId() ?? list[0]?.id ?? "";
    if (active) {
      setActiveId(active);
      setActiveProjectId(active);
    }
  }, []);

  useEffect(() => {
    void refresh().catch((err) => setMessage(String(err)));
  }, [refresh]);

  function activate(id: string) {
    setActiveProjectId(id);
    setActiveId(id);
    setMessage(`Active project set to ${id}`);
  }

  async function onRename(e: FormEvent) {
    e.preventDefault();
    if (!renameId || !renameValue.trim()) return;
    setBusy(true);
    setMessage(null);
    try {
      await updateProject(renameId, { name: renameValue.trim() });
      setRenameId(null);
      setRenameValue("");
      await refresh();
      setMessage("Project renamed.");
    } catch (err) {
      setMessage(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <div className="panel">
        <h2>Projects</h2>
        <p className="muted">
          Browse local SQLite projects, set the active workspace, and jump into
          import / edit workflows. Files stay on disk at their original paths.
        </p>
        <div className="btn-row">
          <Link className="btn primary" to="/projects/new">
            New project
          </Link>
          <Link className="btn" to="/import">
            Import
          </Link>
          <button type="button" className="btn" onClick={() => void refresh()}>
            Refresh
          </button>
        </div>
        {message ? <pre className="log-block">{message}</pre> : null}
      </div>

      <div className="panel">
        {!projects.length ? (
          <p className="muted">
            No projects yet. <Link to="/projects/new">Create one</Link> to start.
          </p>
        ) : (
          <table className="data-table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Status</th>
                <th>Assets</th>
                <th>Exports</th>
                <th>Updated</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {projects.map((p) => (
                <tr key={p.id}>
                  <td>
                    {p.name}
                    {p.id === activeId ? (
                      <span className="nav-badge" style={{ marginLeft: "0.5rem" }}>
                        Active
                      </span>
                    ) : null}
                  </td>
                  <td>{p.status}</td>
                  <td>
                    {p.asset_count ?? "—"}
                    {typeof p.video_count === "number"
                      ? ` (${p.video_count} video)`
                      : ""}
                  </td>
                  <td>{p.export_count ?? "—"}</td>
                  <td className="mono">{p.updated_at}</td>
                  <td>
                    <div className="btn-row">
                      <button
                        type="button"
                        className="btn small"
                        disabled={p.id === activeId}
                        onClick={() => activate(p.id)}
                      >
                        Open
                      </button>
                      <Link className="btn small" to="/media" onClick={() => activate(p.id)}>
                        Media
                      </Link>
                      <button
                        type="button"
                        className="btn small"
                        onClick={() => {
                          setRenameId(p.id);
                          setRenameValue(p.name);
                        }}
                      >
                        Rename
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {renameId ? (
        <div className="panel">
          <h2>Rename project</h2>
          <form className="form-stack" onSubmit={onRename}>
            <label>
              New name
              <input
                value={renameValue}
                onChange={(e) => setRenameValue(e.target.value)}
                minLength={1}
                maxLength={200}
                required
              />
            </label>
            <div className="btn-row">
              <button
                type="submit"
                className="btn primary"
                disabled={busy || !renameValue.trim()}
              >
                Save
              </button>
              <button
                type="button"
                className="btn"
                onClick={() => {
                  setRenameId(null);
                  setRenameValue("");
                }}
              >
                Cancel
              </button>
            </div>
          </form>
        </div>
      ) : null}
    </>
  );
}

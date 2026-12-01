import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  createAutoEdit,
  getActiveProjectId,
  listAssets,
  listEditDecisions,
  listProjects,
  renderEditDecision,
  setActiveProjectId,
  type Asset,
  type EditDecision,
  type Project,
} from "@/lib/api";

export function AutoEditPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState(getActiveProjectId() ?? "");
  const [assets, setAssets] = useState<Asset[]>([]);
  const [assetId, setAssetId] = useState("");
  const [transition, setTransition] = useState("cut");
  const [preset, setPreset] = useState("natural");
  const [decisions, setDecisions] = useState<EditDecision[]>([]);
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
    void Promise.all([listAssets(projectId), listEditDecisions(projectId)])
      .then(([a, d]) => {
        const videos = a.filter((x) => x.kind === "video");
        setAssets(videos);
        setDecisions(d);
        if (!assetId && videos[0]) setAssetId(videos[0].id);
      })
      .catch((err) => setLog(String(err)));
  }, [projectId, assetId]);

  async function run() {
    if (!projectId || !assetId) return;
    setBusy(true);
    setLog("Building edit decisions…");
    try {
      const result = await createAutoEdit(projectId, {
        asset_id: assetId,
        transition,
        colour_preset: preset,
        soft_captions: true,
        burn_captions: false,
        sync: true,
      });
      const flags = result.flags ?? [];
      setLog(
        `Ready: ${result.edl.segments.length} segment(s), ${flags.length} flag(s).\n` +
          flags.map((f) => `• ${f.type}: ${f.message ?? ""}`).join("\n"),
      );
      setDecisions(await listEditDecisions(projectId));
    } catch (err) {
      setLog(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  async function render(id: string) {
    setBusy(true);
    setLog("Rendering…");
    try {
      const result = await renderEditDecision(id, true);
      setLog(
        `Export ${result.export.status}: ${result.export.output_path}\n` +
          `Duration ${result.probe.duration_ms} ms · grade ${result.grade.id}`,
      );
    } catch (err) {
      setLog(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <div className="panel">
        <h2>Automatic AI Editor</h2>
        <p className="muted">
          Removes long pauses conservatively, protects transcript speech, and
          assembles scene-aware keep segments. Uncertain cuts are flagged — never
          silently dropped.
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
          <label>
            Video asset
            <select value={assetId} onChange={(e) => setAssetId(e.target.value)}>
              <option value="">Select…</option>
              {assets.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.filename ?? a.path}
                </option>
              ))}
            </select>
          </label>
          <label>
            Transition
            <select value={transition} onChange={(e) => setTransition(e.target.value)}>
              <option value="cut">Cut</option>
              <option value="fade">Fade</option>
              <option value="crossfade">Crossfade (fade edges)</option>
            </select>
          </label>
          <label>
            Colour preset
            <select value={preset} onChange={(e) => setPreset(e.target.value)}>
              <option value="natural">Natural</option>
              <option value="cinematic">Cinematic</option>
              <option value="cool">Cool</option>
              <option value="warm">Warm</option>
            </select>
          </label>
          <div className="btn-row">
            <button
              type="button"
              className="btn primary"
              disabled={busy || !assetId}
              onClick={() => void run()}
            >
              Run Auto Edit
            </button>
            <Link className="btn" to="/captions">
              Captions
            </Link>
            <Link className="btn" to="/color">
              Colour
            </Link>
          </div>
          <div className="stub-note">
            Need natural-language directing? Use{" "}
            <Link to="/ai-director">AI Director</Link> (offline rule-based +
            consent-gated cloud stubs).
          </div>
        </div>
        {log ? <pre className="log-block">{log}</pre> : null}
      </div>

      <div className="panel">
        <h2>Edit decisions</h2>
        {!decisions.length ? (
          <p className="muted">None yet. Import media and run Auto Edit.</p>
        ) : (
          <table className="data-table">
            <thead>
              <tr>
                <th>Status</th>
                <th>Transition</th>
                <th>Colour</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {decisions.map((d) => (
                <tr key={d.id}>
                  <td>{d.status}</td>
                  <td>{d.transition}</td>
                  <td>{d.colour_preset}</td>
                  <td>
                    <button
                      type="button"
                      className="btn small"
                      disabled={busy}
                      onClick={() => void render(d.id)}
                    >
                      Render MP4
                    </button>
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

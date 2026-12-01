import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  getActiveProjectId,
  listMotionRenders,
  listMotionTemplates,
  listProjects,
  previewMotionGraphics,
  setActiveProjectId,
  type Project,
} from "@/lib/api";

export function MotionGraphicsPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState(getActiveProjectId() ?? "");
  const [templates, setTemplates] = useState<Array<Record<string, unknown>>>([]);
  const [remotion, setRemotion] = useState<Record<string, unknown> | null>(null);
  const [renders, setRenders] = useState<Array<Record<string, unknown>>>([]);
  const [title, setTitle] = useState("Studio Preview");
  const [lowerThird, setLowerThird] = useState("Lower third");
  const [endCard, setEndCard] = useState("Thanks for watching");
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
    void listMotionTemplates().then((r) => {
      setTemplates(r.templates);
      setRemotion(r.remotion);
    });
  }, []);

  useEffect(() => {
    if (!projectId) return;
    void listMotionRenders(projectId).then(setRenders);
  }, [projectId]);

  async function runPreview() {
    if (!projectId) return;
    setBusy(true);
    setLog("Rendering ASS/ffmpeg preview…");
    try {
      const result = await previewMotionGraphics(projectId, {
        title,
        lower_third: lowerThird,
        end_card: endCard,
        style: "social",
        duration_s: 5,
      });
      setLog(
        `Preview ${result.render.id}\n${result.render.preview_path}\nRemotion: ${String(result.remotion.status)}`,
      );
      setRenders(await listMotionRenders(projectId));
    } catch (err) {
      setLog(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="panel">
      <h2>Motion Graphics</h2>
      <p className="muted">
        Deterministic titles, lower-thirds, and end cards via ASS + FFmpeg.
        Remotion React compositions are scaffolded under{" "}
        <span className="mono">apps/motion-graphics</span> but render is pending.
      </p>

      {remotion ? (
        <div className="stub-note" style={{ marginTop: "0.75rem" }}>
          Remotion status: <strong>{String(remotion.status)}</strong> —{" "}
          {String(remotion.note)}
        </div>
      ) : null}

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
          Title
          <input value={title} onChange={(e) => setTitle(e.target.value)} />
        </label>
        <label>
          Lower third
          <input
            value={lowerThird}
            onChange={(e) => setLowerThird(e.target.value)}
          />
        </label>
        <label>
          End card
          <input value={endCard} onChange={(e) => setEndCard(e.target.value)} />
        </label>
      </div>

      <div className="btn-row" style={{ marginTop: "0.85rem" }}>
        <button
          type="button"
          className="btn primary"
          disabled={!projectId || busy}
          onClick={() => void runPreview()}
        >
          Render preview
        </button>
        <Link to="/auto-edit" className="btn">
          Auto Edit
        </Link>
      </div>

      <h3 style={{ marginTop: "1.25rem" }}>Templates</h3>
      <ul className="list-plain">
        {templates.map((t) => (
          <li key={String(t.id)}>
            <strong>{String(t.name)}</strong>{" "}
            <span className="muted mono">({String(t.engine)})</span>
          </li>
        ))}
      </ul>

      {renders.length > 0 ? (
        <>
          <h3 style={{ marginTop: "1rem" }}>Recent renders</h3>
          <ul className="list-plain">
            {renders.slice(0, 5).map((r) => (
              <li key={String(r.id)} className="mono">
                {String(r.preview_path || r.output_path)}
              </li>
            ))}
          </ul>
        </>
      ) : null}

      {log ? <pre className="log-block">{log}</pre> : null}
    </div>
  );
}

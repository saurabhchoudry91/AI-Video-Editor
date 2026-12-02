import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  buildCaptions,
  getActiveProjectId,
  listAssets,
  listCaptions,
  listProjects,
  setActiveProjectId,
  type Asset,
  type Project,
} from "@/lib/api";

export function CaptionsPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState(getActiveProjectId() ?? "");
  const [assets, setAssets] = useState<Asset[]>([]);
  const [assetId, setAssetId] = useState("");
  const [language, setLanguage] = useState("en");
  const [preview, setPreview] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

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
    void listAssets(projectId).then((a) => {
      const usable = a.filter((x) => x.kind === "video" || x.kind === "audio");
      setAssets(usable);
      if (!assetId && usable[0]) setAssetId(usable[0].id);
    });
  }, [projectId, assetId]);

  async function generate() {
    if (!assetId) return;
    setError(null);
    try {
      const result = await buildCaptions(assetId, language);
      setPreview(result.preview);
      setNote(result.font_note);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  async function refreshList() {
    if (!assetId) return;
    const caps = await listCaptions(assetId);
    setNote(
      caps.length
        ? `${caps.length} caption track(s). Latest: ${caps[0].path}`
        : "No caption tracks yet.",
    );
  }

  return (
    <div className="panel">
      <h2>Captions</h2>
      <p className="muted">
        Builds English SRT + ASS from transcripts (sentence/segment level). Soft
        sidecar on export; burn-in available via Auto Edit render. In-app cue
        editor is not implemented yet.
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
          Asset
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
          Language
          <select value={language} onChange={(e) => setLanguage(e.target.value)}>
            <option value="en">English (ready)</option>
            <option value="hi">Hindi (font path noted)</option>
            <option value="te">Telugu (font path noted)</option>
          </select>
        </label>
        <div className="btn-row">
          <button type="button" className="btn primary" onClick={() => void generate()}>
            Generate SRT + ASS
          </button>
          <button type="button" className="btn" onClick={() => void refreshList()}>
            List tracks
          </button>
          <Link className="btn" to="/transcription">
            Transcription
          </Link>
          <Link className="btn" to="/auto-edit">
            Auto Edit
          </Link>
        </div>
        <div className="stub-note">
          Editable caption timeline UI: Not implemented yet — edit the SRT/ASS
          files externally.
        </div>
        {note ? <p className="muted">{note}</p> : null}
        {error ? <p className="error-text">{error}</p> : null}
        {preview ? <pre className="log-block">{preview}</pre> : null}
      </div>
    </div>
  );
}

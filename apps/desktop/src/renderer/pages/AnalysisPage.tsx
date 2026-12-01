import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  analyzeReference,
  getActiveProjectId,
  listAssets,
  listProjects,
  listStyleProfiles,
  setActiveProjectId,
  type Asset,
  type Project,
} from "@/lib/api";

export function AnalysisPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState(getActiveProjectId() ?? "");
  const [assets, setAssets] = useState<Asset[]>([]);
  const [assetId, setAssetId] = useState("");
  const [attested, setAttested] = useState(false);
  const [name, setName] = useState("");
  const [profiles, setProfiles] = useState<Array<Record<string, unknown>>>([]);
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
    void listAssets(projectId).then((a) => {
      const videos = a.filter((x) => x.kind === "video");
      setAssets(videos);
      if (videos[0]) setAssetId(videos[0].id);
    });
    void listStyleProfiles(projectId).then(setProfiles);
  }, [projectId]);

  async function onAnalyze() {
    if (!projectId || !assetId) return;
    setBusy(true);
    setLog(null);
    try {
      const result = await analyzeReference(projectId, {
        asset_id: assetId,
        name: name || undefined,
        owner_attested: attested,
      });
      setLog(JSON.stringify(result.analysis ?? result, null, 2));
      setProfiles(await listStyleProfiles(projectId));
    } catch (err) {
      setLog(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="panel">
      <h2>Reference · Style Analysis</h2>
      <p className="muted">
        Import a user-owned reference clip (via Media Library) and extract a
        reusable style profile: shot duration, rhythm, transitions, colour
        palette summary, caption density, aspect, and audio balance. Profiles
        never copy logos or music.
      </p>

      <div className="stub-note" role="status">
        Scene detection jobs still run from{" "}
        <Link to="/media">Media Library</Link>. This page focuses on reference
        style profiles.
      </div>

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
          Reference asset
          <select value={assetId} onChange={(e) => setAssetId(e.target.value)}>
            <option value="">Select…</option>
            {assets.map((a) => (
              <option key={a.id} value={a.id}>
                {a.filename || a.id}
              </option>
            ))}
          </select>
        </label>
        <label>
          Profile name
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Travel reference"
          />
        </label>
      </div>

      <label style={{ display: "flex", gap: "0.5rem", marginTop: "0.75rem" }}>
        <input
          type="checkbox"
          checked={attested}
          onChange={(e) => setAttested(e.target.checked)}
        />
        I own or am licensed to use this reference (required)
      </label>

      <div className="btn-row" style={{ marginTop: "0.85rem" }}>
        <button
          type="button"
          className="btn primary"
          disabled={!projectId || !assetId || busy}
          onClick={() => void onAnalyze()}
        >
          Analyze reference
        </button>
        <Link to="/timeline" className="btn">
          Timeline
        </Link>
        <Link to="/broll" className="btn">
          B-Roll
        </Link>
      </div>

      <h3 style={{ marginTop: "1.1rem" }}>Saved profiles</h3>
      <ul className="list-plain">
        {profiles.map((p) => (
          <li key={String(p.id)}>
            <strong>{String(p.name)}</strong> · source {String(p.source_asset_id)}
          </li>
        ))}
        {!profiles.length ? (
          <li className="muted">No style profiles yet.</li>
        ) : null}
      </ul>

      {log ? <pre className="log-block">{log}</pre> : null}
    </div>
  );
}

import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  getActiveProjectId,
  listAssets,
  listBroll,
  listProjects,
  recommendBroll,
  runTracking,
  setActiveProjectId,
  trackingCapabilities,
  type Asset,
  type Project,
} from "@/lib/api";

export function BrollPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState(getActiveProjectId() ?? "");
  const [assets, setAssets] = useState<Asset[]>([]);
  const [primaryId, setPrimaryId] = useState("");
  const [keywords, setKeywords] = useState("");
  const [suggestions, setSuggestions] = useState<Array<Record<string, unknown>>>(
    [],
  );
  const [caps, setCaps] = useState<Record<string, unknown> | null>(null);
  const [trackLog, setTrackLog] = useState<string | null>(null);
  const [log, setLog] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    void trackingCapabilities().then(setCaps).catch(() => setCaps(null));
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
      setAssets(a);
      const video = a.find((x) => x.kind === "video");
      if (video) setPrimaryId(video.id);
    });
    void listBroll(projectId).then(setSuggestions);
  }, [projectId]);

  async function onRecommend() {
    if (!projectId) return;
    setBusy(true);
    setLog(null);
    try {
      const kw = keywords
        .split(/[,\s]+/)
        .map((s) => s.trim())
        .filter(Boolean);
      const result = await recommendBroll(projectId, {
        primary_asset_id: primaryId || undefined,
        keywords: kw.length ? kw : undefined,
        licence_type: "project_owned",
        attribution: "Project media pool",
      });
      setSuggestions(
        (result.suggestions as Array<Record<string, unknown>>) ?? [],
      );
      setLog(
        JSON.stringify(
          {
            keywords: result.keywords,
            fallback_a_roll: result.fallback_a_roll,
            stock_downloads: result.stock_downloads,
            pool: result.pool,
          },
          null,
          2,
        ),
      );
    } catch (err) {
      setLog(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  async function onTrack() {
    if (!projectId || !primaryId) return;
    setBusy(true);
    try {
      const result = await runTracking(projectId, {
        asset_id: primaryId,
        max_frames: 20,
      });
      setTrackLog(JSON.stringify(result, null, 2));
    } catch (err) {
      setTrackLog(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="panel">
      <h2>B-Roll</h2>
      <p className="muted">
        Recommend cutaways from project footage and stills using transcript
        keywords. Licence/attribution recorded. No unauthorized stock downloads —
        falls back to A-roll when the pool is empty.
      </p>

      <div className="form-stack" style={{ marginTop: "0.85rem" }}>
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
          Primary A-roll
          <select
            value={primaryId}
            onChange={(e) => setPrimaryId(e.target.value)}
          >
            <option value="">Select…</option>
            {assets
              .filter((a) => a.kind === "video")
              .map((a) => (
                <option key={a.id} value={a.id}>
                  {a.filename || a.id}
                </option>
              ))}
          </select>
        </label>
        <label>
          Keywords (optional override)
          <input
            value={keywords}
            onChange={(e) => setKeywords(e.target.value)}
            placeholder="city, car, interview"
          />
        </label>
      </div>

      <div className="btn-row" style={{ marginTop: "0.75rem" }}>
        <button
          type="button"
          className="btn primary"
          disabled={!projectId || busy}
          onClick={() => void onRecommend()}
        >
          Recommend B-roll
        </button>
        <button
          type="button"
          className="btn"
          disabled={!projectId || !primaryId || busy}
          onClick={() => void onTrack()}
        >
          Run subject tracking
        </button>
        <Link to="/timeline" className="btn">
          Timeline
        </Link>
        <Link to="/analysis" className="btn">
          Reference
        </Link>
      </div>

      <h3 style={{ marginTop: "1.1rem" }}>Suggestions</h3>
      <ul className="list-plain">
        {suggestions.map((s) => (
          <li key={String(s.id)}>
            <strong>{String(s.asset_id)}</strong> · score {String(s.score)} ·{" "}
            {String(s.keyword || "—")} · {String(s.licence_type)} ·{" "}
            {String(s.reason)}
          </li>
        ))}
        {!suggestions.length ? (
          <li className="muted">No suggestions yet.</li>
        ) : null}
      </ul>

      {caps ? (
        <>
          <h3 style={{ marginTop: "1rem" }}>Tracking capabilities</h3>
          <pre className="log-block">{JSON.stringify(caps, null, 2)}</pre>
        </>
      ) : null}

      {log ? <pre className="log-block">{log}</pre> : null}
      {trackLog ? <pre className="log-block">{trackLog}</pre> : null}
    </div>
  );
}

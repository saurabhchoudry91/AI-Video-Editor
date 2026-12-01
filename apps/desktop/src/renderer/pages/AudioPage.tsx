import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  fetchAudioTargets,
  fetchMusicStatus,
  getActiveProjectId,
  importMusicTrack,
  listMusicTracks,
  listProjects,
  listSfxAssets,
  listSfxPlacements,
  planSfx,
  recommendMusic,
  setActiveProjectId,
  type Project,
} from "@/lib/api";

export function AudioPage() {
  const [targets, setTargets] = useState<Record<string, unknown> | null>(null);
  const [musicStatus, setMusicStatus] = useState<Record<string, unknown> | null>(
    null,
  );
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState(getActiveProjectId() ?? "");
  const [tracks, setTracks] = useState<Array<Record<string, unknown>>>([]);
  const [sfx, setSfx] = useState<Array<Record<string, unknown>>>([]);
  const [placements, setPlacements] = useState<Array<Record<string, unknown>>>(
    [],
  );
  const [path, setPath] = useState("");
  const [licenceType, setLicenceType] = useState("owned");
  const [licenceNotes, setLicenceNotes] = useState("");
  const [attested, setAttested] = useState(false);
  const [presetId, setPresetId] = useState("youtube_shorts");
  const [log, setLog] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function refresh(pid: string) {
    const [t, s, p] = await Promise.all([
      listMusicTracks(pid || null),
      listSfxAssets(),
      pid ? listSfxPlacements(pid) : Promise.resolve([]),
    ]);
    setTracks(t);
    setSfx(s.assets);
    setPlacements(p);
  }

  useEffect(() => {
    void fetchAudioTargets().then(setTargets).catch(() => setTargets(null));
    void fetchMusicStatus().then(setMusicStatus).catch(() => setMusicStatus(null));
    void listProjects().then((list) => {
      setProjects(list);
      const active = getActiveProjectId() ?? list[0]?.id ?? "";
      if (active) {
        setProjectId(active);
        setActiveProjectId(active);
      }
    });
    void listSfxAssets().then((r) => setSfx(r.assets));
  }, []);

  useEffect(() => {
    void refresh(projectId).catch(() => undefined);
  }, [projectId]);

  async function onImport() {
    setBusy(true);
    setLog(null);
    try {
      const result = await importMusicTrack({
        path,
        licence_type: licenceType,
        licence_notes: licenceNotes || undefined,
        owner_attested: attested,
        project_id: projectId || null,
      });
      setLog(
        `Imported ${String(result.track.title)} · BPM ${String(result.track.tempo_bpm)} · mood ${String(result.track.mood)}`,
      );
      await refresh(projectId);
    } catch (err) {
      setLog(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  async function onRecommend() {
    setBusy(true);
    try {
      const rec = await recommendMusic({
        project_id: projectId || null,
        preset_id: presetId,
      });
      setLog(
        rec.length
          ? `Recommended:\n${rec.map((t) => `${String(t.title)} (${String(t.mood)}, ${String(t.tempo_bpm)} BPM)`).join("\n")}`
          : "No tracks yet — import user-owned music first.",
      );
    } catch (err) {
      setLog(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  async function onPlanSfx() {
    if (!projectId) return;
    setBusy(true);
    try {
      const result = await planSfx(projectId, {
        transition_times_ms: [0, 2500, 5000, 7500, 10000],
        intensity: "subtle",
      });
      setLog(`Placed ${result.placements.length} sparse SFX event(s)`);
      setPlacements(await listSfxPlacements(projectId));
    } catch (err) {
      setLog(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="panel">
      <h2>Audio · Music · SFX</h2>
      <p className="muted">
        Loudness targets, user-owned music library (licence attestation required),
        and sparse procedural whoosh/impact SFX. Public music is never assumed free.
      </p>

      {targets ? (
        <>
          <h3>Loudness targets</h3>
          <pre className="log-block">{JSON.stringify(targets, null, 2)}</pre>
        </>
      ) : (
        <p className="muted">Loading targets…</p>
      )}

      <h3 style={{ marginTop: "1.25rem" }}>Music library</h3>
      {musicStatus ? (
        <p className="muted">
          Licence types: {JSON.stringify(musicStatus.licence_types)}. Stock
          downloads: {String(musicStatus.stock_downloads)}.
        </p>
      ) : null}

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
          Local audio path
          <input
            value={path}
            onChange={(e) => setPath(e.target.value)}
            placeholder="/path/to/your-track.wav"
          />
        </label>
        <label>
          Licence type
          <select
            value={licenceType}
            onChange={(e) => setLicenceType(e.target.value)}
          >
            <option value="owned">owned</option>
            <option value="licensed">licensed</option>
            <option value="cc0">cc0</option>
            <option value="cc-by">cc-by</option>
            <option value="custom">custom</option>
          </select>
        </label>
        <label>
          Licence notes
          <input
            value={licenceNotes}
            onChange={(e) => setLicenceNotes(e.target.value)}
          />
        </label>
        <label>
          Preset (recommend)
          <select
            value={presetId}
            onChange={(e) => setPresetId(e.target.value)}
          >
            <option value="youtube_shorts">youtube_shorts</option>
            <option value="instagram_viral">instagram_viral</option>
            <option value="cinematic_travel">cinematic_travel</option>
            <option value="documentary">documentary</option>
            <option value="talking_head">talking_head</option>
          </select>
        </label>
      </div>

      <label style={{ display: "flex", gap: "0.5rem", marginTop: "0.75rem" }}>
        <input
          type="checkbox"
          checked={attested}
          onChange={(e) => setAttested(e.target.checked)}
        />
        I own or am licensed to use this track (required)
      </label>

      <div className="btn-row" style={{ marginTop: "0.85rem" }}>
        <button
          type="button"
          className="btn primary"
          disabled={!path || busy}
          onClick={() => void onImport()}
        >
          Import music
        </button>
        <button
          type="button"
          className="btn"
          disabled={busy}
          onClick={() => void onRecommend()}
        >
          Recommend by preset
        </button>
      </div>

      <ul className="list-plain" style={{ marginTop: "0.75rem" }}>
        {tracks.map((t) => (
          <li key={String(t.id)}>
            <strong>{String(t.title)}</strong> — {String(t.mood)} ·{" "}
            {String(t.tempo_bpm)} BPM · licence {String(t.licence_type)}
          </li>
        ))}
        {!tracks.length ? (
          <li className="muted">No imported tracks yet.</li>
        ) : null}
      </ul>

      <h3 style={{ marginTop: "1.25rem" }}>Sound effects</h3>
      <p className="muted">
        Bundled procedural MIT-style whoosh/impact only — no copyrighted stock.
        Auto-placement is sparse at earned transitions.
      </p>
      <ul className="list-plain">
        {sfx.map((a) => (
          <li key={String(a.id)}>
            <span className="mono">{String(a.slug)}</span> · {String(a.kind)} ·{" "}
            {String(a.licence)} · vol {String(a.default_volume)}
          </li>
        ))}
      </ul>
      <div className="btn-row" style={{ marginTop: "0.5rem" }}>
        <button
          type="button"
          className="btn"
          disabled={!projectId || busy}
          onClick={() => void onPlanSfx()}
        >
          Plan sparse SFX
        </button>
        <Link to="/transitions" className="btn">
          Transitions
        </Link>
        <Link to="/motion-graphics" className="btn">
          Motion Graphics
        </Link>
      </div>
      {placements.length ? (
        <ul className="list-plain" style={{ marginTop: "0.5rem" }}>
          {placements.map((p) => (
            <li key={String(p.id)}>
              @{String(p.at_ms)}ms · vol {String(p.volume)} · fade{" "}
              {String(p.fade_in_ms)}/{String(p.fade_out_ms)}ms
            </li>
          ))}
        </ul>
      ) : null}

      {log ? <pre className="log-block">{log}</pre> : null}

      <div className="stub-note" style={{ marginTop: "0.85rem" }}>
        Multi-track mixer UI / stem export: Not implemented yet. Ducking still
        uses <span className="mono">music_asset_id</span> on Auto Edit decisions.
      </div>
    </div>
  );
}

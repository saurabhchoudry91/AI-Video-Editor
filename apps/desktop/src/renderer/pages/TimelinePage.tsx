import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  createTimeline,
  getActiveProjectId,
  getTimeline,
  listAssets,
  listProjects,
  listTimelines,
  setActiveProjectId,
  timelineOp,
  timelineRedo,
  timelineUndo,
  type Asset,
  type Project,
} from "@/lib/api";

type Clip = {
  id: string;
  track_id: string;
  asset_id: string;
  timeline_in_ms: number;
  timeline_out_ms: number;
  transition?: string;
};

type Track = { id: string; kind: string; name: string };

const PX_PER_MS = 0.04;

export function TimelinePage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState(getActiveProjectId() ?? "");
  const [assets, setAssets] = useState<Asset[]>([]);
  const [timelineId, setTimelineId] = useState<string | null>(null);
  const [tracks, setTracks] = useState<Track[]>([]);
  const [clips, setClips] = useState<Clip[]>([]);
  const [playhead, setPlayhead] = useState(0);
  const [assetId, setAssetId] = useState("");
  const [trackId, setTrackId] = useState("v1");
  const [selected, setSelected] = useState<string | null>(null);
  const [undoDepth, setUndoDepth] = useState(0);
  const [redoDepth, setRedoDepth] = useState(0);
  const [limits, setLimits] = useState<string | null>(null);
  const [log, setLog] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const durationMs = useMemo(() => {
    if (!clips.length) return 8000;
    return Math.max(8000, ...clips.map((c) => c.timeline_out_ms)) + 1000;
  }, [clips]);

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
      setAssets(a);
      const video = a.find((x) => x.kind === "video");
      if (video) setAssetId(video.id);
    });
    void listTimelines(projectId).then(async (tls) => {
      if (tls[0]) {
        setTimelineId(tls[0].id);
        await applyView(await getTimeline(tls[0].id));
      } else {
        setTimelineId(null);
        setTracks([]);
        setClips([]);
      }
    });
  }, [projectId]);

  async function applyView(view: Record<string, unknown>) {
    const state = view.state as {
      tracks: Track[];
      clips: Clip[];
      playhead_ms: number;
    };
    setTracks(state.tracks ?? []);
    setClips(state.clips ?? []);
    setPlayhead(state.playhead_ms ?? 0);
    setUndoDepth(Number(view.undo_depth ?? 0));
    setRedoDepth(Number(view.redo_depth ?? 0));
    const lim = view.limits as { playback?: string } | undefined;
    setLimits(lim?.playback ?? null);
    const tl = view.timeline as { id: string };
    setTimelineId(tl.id);
  }

  async function ensureTimeline() {
    if (!projectId) return null;
    if (timelineId) return timelineId;
    const view = await createTimeline(projectId);
    await applyView(view);
    return (view.timeline as { id: string }).id;
  }

  async function onCreate() {
    if (!projectId) return;
    setBusy(true);
    try {
      const view = await createTimeline(projectId, "Main Timeline");
      await applyView(view);
      setLog("Created timeline");
    } catch (err) {
      setLog(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  async function onPlace() {
    const id = await ensureTimeline();
    if (!id || !assetId) return;
    setBusy(true);
    try {
      const view = await timelineOp(id, "place", {
        asset_id: assetId,
        track_id: trackId,
        transition: "cut",
      });
      await applyView(view);
      setLog(`Placed clip on ${trackId}`);
    } catch (err) {
      setLog(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  async function onNudge(ms: number) {
    if (!timelineId || !selected) return;
    const clip = clips.find((c) => c.id === selected);
    if (!clip) return;
    const view = await timelineOp(timelineId, "move", {
      clip_id: selected,
      timeline_in_ms: Math.max(0, clip.timeline_in_ms + ms),
    });
    await applyView(view);
  }

  async function onTrim(edge: "in" | "out", delta: number) {
    if (!timelineId || !selected) return;
    const clip = clips.find((c) => c.id === selected);
    if (!clip) return;
    const payload =
      edge === "in"
        ? { clip_id: selected, source_in_ms: Math.max(0, delta) }
        : {
            clip_id: selected,
            source_out_ms:
              clip.timeline_out_ms - clip.timeline_in_ms + Math.max(100, delta),
          };
    // For out trim, compute absolute source_out from current duration
    if (edge === "out") {
      const dur = clip.timeline_out_ms - clip.timeline_in_ms;
      payload.source_out_ms = Math.max(100, dur + delta);
    }
    const view = await timelineOp(timelineId, "trim", {
      clip_id: selected,
      ...(edge === "in"
        ? { source_in_ms: 0, source_out_ms: Math.max(200, clip.timeline_out_ms - clip.timeline_in_ms - 200) }
        : {
            source_in_ms: 0,
            source_out_ms: Math.max(200, clip.timeline_out_ms - clip.timeline_in_ms + delta),
          }),
    });
    await applyView(view);
  }

  async function onSetTransition(kind: string) {
    if (!timelineId || !selected) return;
    const view = await timelineOp(timelineId, "set_transition", {
      clip_id: selected,
      transition: kind,
    });
    await applyView(view);
  }

  async function onScrub(ms: number) {
    setPlayhead(ms);
    if (!timelineId) return;
    const view = await timelineOp(timelineId, "set_playhead", {
      playhead_ms: ms,
    });
    await applyView(view);
  }

  const previewAsset = assets.find(
    (a) => a.id === (clips.find((c) => c.id === selected)?.asset_id ?? assetId),
  );

  return (
    <div className="panel">
      <h2>Timeline Editor</h2>
      <p className="muted">
        Multitrack V1/V2 + A1/A2 with place / move / trim / transitions and
        SQLite undo/redo. Syncs a structured EDL snapshot when clips exist.
      </p>

      {limits ? (
        <div className="stub-note" role="status">
          Playback limits: {limits}
        </div>
      ) : null}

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
          Asset to place
          <select value={assetId} onChange={(e) => setAssetId(e.target.value)}>
            <option value="">Select…</option>
            {assets.map((a) => (
              <option key={a.id} value={a.id}>
                {a.filename || a.id} ({a.kind})
              </option>
            ))}
          </select>
        </label>
        <label>
          Track
          <select value={trackId} onChange={(e) => setTrackId(e.target.value)}>
            <option value="v1">V1</option>
            <option value="v2">V2</option>
            <option value="a1">A1</option>
            <option value="a2">A2</option>
          </select>
        </label>
      </div>

      <div className="btn-row wrap" style={{ marginTop: "0.75rem" }}>
        <button type="button" className="btn primary" disabled={!projectId || busy} onClick={() => void onCreate()}>
          New timeline
        </button>
        <button type="button" className="btn" disabled={!assetId || busy} onClick={() => void onPlace()}>
          Place clip
        </button>
        <button type="button" className="btn" disabled={!selected} onClick={() => void onNudge(-500)}>
          ← 0.5s
        </button>
        <button type="button" className="btn" disabled={!selected} onClick={() => void onNudge(500)}>
          0.5s →
        </button>
        <button type="button" className="btn" disabled={!selected} onClick={() => void onTrim("out", -300)}>
          Trim −
        </button>
        <button type="button" className="btn" disabled={!selected} onClick={() => void onTrim("out", 300)}>
          Trim +
        </button>
        <button type="button" className="btn" disabled={!selected} onClick={() => void onSetTransition("cut")}>
          Cut
        </button>
        <button type="button" className="btn" disabled={!selected} onClick={() => void onSetTransition("fade")}>
          Fade
        </button>
        <button
          type="button"
          className="btn"
          disabled={!timelineId || undoDepth < 1}
          onClick={() => timelineId && void timelineUndo(timelineId).then(applyView)}
        >
          Undo ({undoDepth})
        </button>
        <button
          type="button"
          className="btn"
          disabled={!timelineId || redoDepth < 1}
          onClick={() => timelineId && void timelineRedo(timelineId).then(applyView)}
        >
          Redo ({redoDepth})
        </button>
        <Link to="/broll" className="btn">
          B-Roll
        </Link>
      </div>

      <div
        className="timeline-board"
        style={{
          marginTop: "1rem",
          border: "1px solid var(--border, #333)",
          borderRadius: 6,
          overflowX: "auto",
          background: "linear-gradient(180deg, #141820, #0f131a)",
          padding: "0.75rem",
        }}
      >
        <div style={{ position: "relative", minWidth: durationMs * PX_PER_MS + 120 }}>
          {tracks.map((track) => (
            <div key={track.id} style={{ display: "flex", marginBottom: 8, minHeight: 44 }}>
              <div
                style={{
                  width: 48,
                  flexShrink: 0,
                  fontSize: 12,
                  color: "#9aa3b2",
                  paddingTop: 12,
                }}
              >
                {track.name}
              </div>
              <div
                style={{
                  position: "relative",
                  flex: 1,
                  height: 40,
                  background: "rgba(255,255,255,0.04)",
                  borderRadius: 4,
                }}
              >
                {clips
                  .filter((c) => c.track_id === track.id)
                  .map((c) => (
                    <button
                      key={c.id}
                      type="button"
                      onClick={() => setSelected(c.id)}
                      style={{
                        position: "absolute",
                        left: c.timeline_in_ms * PX_PER_MS,
                        width: Math.max(
                          8,
                          (c.timeline_out_ms - c.timeline_in_ms) * PX_PER_MS,
                        ),
                        top: 4,
                        bottom: 4,
                        border: selected === c.id ? "2px solid #6cb6ff" : "1px solid #3a4556",
                        borderRadius: 4,
                        background:
                          track.kind === "audio"
                            ? "linear-gradient(90deg, #2a5a45, #1e3f32)"
                            : "linear-gradient(90deg, #3a5080, #2a3a5c)",
                        color: "#e8eef7",
                        fontSize: 11,
                        overflow: "hidden",
                        cursor: "pointer",
                        textAlign: "left",
                        padding: "0 6px",
                      }}
                      title={`${c.id} · ${c.transition ?? "cut"}`}
                    >
                      {c.transition ?? "cut"}
                    </button>
                  ))}
              </div>
            </div>
          ))}
          <input
            type="range"
            min={0}
            max={durationMs}
            value={playhead}
            onChange={(e) => void onScrub(Number(e.target.value))}
            style={{ width: "100%", marginTop: 8 }}
            aria-label="Playhead scrub"
          />
          <div className="muted" style={{ fontSize: 12 }}>
            Playhead {playhead} ms
          </div>
        </div>
      </div>

      {previewAsset?.path ? (
        <div style={{ marginTop: "1rem" }}>
          <h3>Preview hook</h3>
          <p className="muted" style={{ fontSize: 13 }}>
            HTML5 element for the selected/source clip when the browser can decode
            it. Not a realtime multitrack compositor.
          </p>
          <video
            key={previewAsset.id}
            controls
            src={`file://${previewAsset.path}`}
            style={{ maxWidth: "100%", maxHeight: 240, background: "#000" }}
          />
          <p className="muted mono" style={{ fontSize: 12 }}>
            {previewAsset.path}
          </p>
        </div>
      ) : null}

      {log ? <pre className="log-block">{log}</pre> : null}
    </div>
  );
}

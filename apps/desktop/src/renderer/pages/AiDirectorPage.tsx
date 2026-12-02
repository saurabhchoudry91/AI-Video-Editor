import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  createDirectorPlan,
  getActiveProjectId,
  listAssets,
  listDirectorPlans,
  listPresets,
  materializeDirectorPlan,
  renderEditDecision,
  setActiveProjectId,
  startChatSession,
  chatMessage,
  chatUndo,
  chatRedo,
  type Asset,
  type Project,
  listProjects,
} from "@/lib/api";

export function AiDirectorPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState(getActiveProjectId() ?? "");
  const [assets, setAssets] = useState<Asset[]>([]);
  const [assetId, setAssetId] = useState("");
  const [presets, setPresets] = useState<Array<{ id: string; name: string }>>([]);
  const [presetId, setPresetId] = useState("talking_head");
  const [platform, setPlatform] = useState("youtube");
  const [styleNotes, setStyleNotes] = useState("");
  const [plans, setPlans] = useState<Array<{ id: string; preset_id: string | null; provider: string }>>([]);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [chatInput, setChatInput] = useState("");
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
    void listPresets().then((p) => setPresets(p.builtin.map((b) => ({ id: b.id, name: b.name }))));
  }, []);

  useEffect(() => {
    if (!projectId) return;
    void Promise.all([listAssets(projectId), listDirectorPlans(projectId)]).then(
      ([a, p]) => {
        const videos = a.filter((x) => x.kind === "video");
        setAssets(videos);
        setPlans(p);
        if (!assetId && videos[0]) setAssetId(videos[0].id);
      },
    );
  }, [projectId, assetId]);

  async function runPlan() {
    if (!projectId || !assetId) return;
    setBusy(true);
    setLog("Planning with rule-based director…");
    try {
      const result = await createDirectorPlan(projectId, {
        asset_id: assetId,
        preset_id: presetId,
        platform,
        style_notes: styleNotes,
        provider: "rule_based",
        sync: true,
      });
      setLog(
        `Plan ${result.plan.id}: ${result.edl.clips.length} clip(s), provider=${result.edl.provider}\n` +
          (result.strategy?.narrative ?? ""),
      );
      setPlans(await listDirectorPlans(projectId));
      const chat = await startChatSession({
        project_id: projectId,
        plan_id: result.plan.id,
      });
      setSessionId(chat.session.id);
    } catch (err) {
      setLog(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  async function materializeAndRender(planId: string) {
    setBusy(true);
    try {
      const mat = await materializeDirectorPlan(planId);
      const rendered = await renderEditDecision(mat.decision.id, true);
      setLog(
        `Rendered via Phase 3 path: ${rendered.export.output_path} (${rendered.probe.duration_ms} ms)`,
      );
    } catch (err) {
      setLog(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  async function sendChat() {
    if (!sessionId || !chatInput.trim()) return;
    setBusy(true);
    try {
      const result = await chatMessage(sessionId, chatInput.trim());
      setChatInput("");
      setLog(
        `Chat patches: ${result.patches.map((p) => p.op).join(", ")}\n` +
          `Clips now: ${result.edl.clips.length}; colour=${result.edl.global_colour.preset}`,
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
        <h2>AI Director</h2>
        <p className="muted">
          Builds a structured EDL from scenes, transcript, silence cues, and
          presets — not full-video vision. Planning stays separate from FFmpeg
          render (materialize → Phase 3 render).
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
            Preset
            <select value={presetId} onChange={(e) => setPresetId(e.target.value)}>
              {presets.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Platform
            <select value={platform} onChange={(e) => setPlatform(e.target.value)}>
              <option value="youtube">YouTube (16:9)</option>
              <option value="youtube_shorts">YouTube Shorts (9:16)</option>
              <option value="instagram_reels">Instagram Reel (9:16)</option>
              <option value="facebook">Facebook (16:9)</option>
              <option value="facebook_feed">Facebook Feed (1:1)</option>
              <option value="linkedin">LinkedIn (16:9)</option>
            </select>
          </label>
          <label>
            Style / instructions
            <textarea
              rows={3}
              value={styleNotes}
              onChange={(e) => setStyleNotes(e.target.value)}
              placeholder="e.g. clean professional, keep energy"
            />
          </label>
          <div className="btn-row">
            <button
              type="button"
              className="btn primary"
              disabled={busy || !assetId}
              onClick={() => void runPlan()}
            >
              Run Director (offline)
            </button>
            <Link className="btn" to="/settings">
              AI Providers
            </Link>
            <Link className="btn" to="/auto-edit">
              Classic Auto Edit
            </Link>
          </div>
          <div className="stub-note">
            Cloud OpenAI/Anthropic strategy generation: stub only — consent gated;
            offline rule-based path is the default that always works.
          </div>
        </div>
        {log ? <pre className="log-block">{log}</pre> : null}
      </div>

      <div className="panel">
        <h2>Plans</h2>
        {!plans.length ? (
          <p className="muted">No director plans yet.</p>
        ) : (
          <table className="data-table">
            <thead>
              <tr>
                <th>Preset</th>
                <th>Provider</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {plans.map((p) => (
                <tr key={p.id}>
                  <td>{p.preset_id}</td>
                  <td>{p.provider}</td>
                  <td>
                    <button
                      type="button"
                      className="btn small"
                      disabled={busy}
                      onClick={() => void materializeAndRender(p.id)}
                    >
                      Materialize + Render
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="panel">
        <h2>AI Chat Editor</h2>
        <p className="muted">
          Natural-language patches on the active EDL with undo/redo. No shell
          commands.
        </p>
        {!sessionId ? (
          <p className="muted">Run Director first to open a chat session on the plan EDL.</p>
        ) : (
          <div className="form-stack">
            <label>
              Command
              <input
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                placeholder='e.g. "make it cinematic with fades"'
              />
            </label>
            <div className="btn-row">
              <button
                type="button"
                className="btn primary"
                disabled={busy}
                onClick={() => void sendChat()}
              >
                Apply
              </button>
              <button
                type="button"
                className="btn"
                disabled={busy}
                onClick={() => void chatUndo(sessionId).then((r) => setLog(`Undo → colour ${r.edl.global_colour.preset}`))}
              >
                Undo
              </button>
              <button
                type="button"
                className="btn"
                disabled={busy}
                onClick={() => void chatRedo(sessionId).then((r) => setLog(`Redo → colour ${r.edl.global_colour.preset}`))}
              >
                Redo
              </button>
            </div>
          </div>
        )}
      </div>
    </>
  );
}

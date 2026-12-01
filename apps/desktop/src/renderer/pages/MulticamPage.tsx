import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  getActiveProjectId,
  listAssets,
  listMulticamGroups,
  listProjects,
  setActiveProjectId,
  syncMulticam,
  type Asset,
  type Project,
} from "@/lib/api";

export function MulticamPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState(getActiveProjectId() ?? "");
  const [assets, setAssets] = useState<Asset[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [groups, setGroups] = useState<Array<Record<string, unknown>>>([]);
  const [prefer, setPrefer] = useState("audio");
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
    void listAssets(projectId).then((a) =>
      setAssets(a.filter((x) => x.kind === "video")),
    );
    void listMulticamGroups(projectId).then(setGroups);
  }, [projectId]);

  function toggle(id: string) {
    setSelected((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id],
    );
  }

  async function onSync() {
    if (!projectId || selected.length < 2) return;
    setBusy(true);
    try {
      const result = await syncMulticam(projectId, {
        asset_ids: selected,
        name: "Motorsport Multicam",
        prefer,
      });
      setLog(JSON.stringify(result, null, 2));
      setGroups(await listMulticamGroups(projectId));
    } catch (err) {
      setLog(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="panel">
      <h2>Multicam Sync</h2>
      <p className="muted">
        Heuristic sync via audio waveform / clap detection / timecode when
        present, then camera-switch decisions for the EDL. Verify before final cut.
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
          Prefer method
          <select value={prefer} onChange={(e) => setPrefer(e.target.value)}>
            <option value="audio">audio / clap</option>
            <option value="timecode">timecode</option>
          </select>
        </label>
      </div>

      <h3 style={{ marginTop: "1rem" }}>Select ≥2 cameras</h3>
      <ul className="list-plain">
        {assets.map((a) => (
          <li key={a.id}>
            <label style={{ display: "flex", gap: "0.5rem" }}>
              <input
                type="checkbox"
                checked={selected.includes(a.id)}
                onChange={() => toggle(a.id)}
              />
              {a.filename || a.id}
            </label>
          </li>
        ))}
        {!assets.length ? <li className="muted">Import videos first.</li> : null}
      </ul>

      <div className="btn-row" style={{ marginTop: "0.75rem" }}>
        <button
          type="button"
          className="btn primary"
          disabled={busy || selected.length < 2}
          onClick={() => void onSync()}
        >
          Sync multicam
        </button>
        <Link to="/motorsport" className="btn">
          Motorsport
        </Link>
        <Link to="/timeline" className="btn">
          Timeline
        </Link>
      </div>

      <h3 style={{ marginTop: "1rem" }}>Groups</h3>
      <ul className="list-plain">
        {groups.map((g) => (
          <li key={String(g.id)}>
            <strong>{String(g.name)}</strong> · {String(g.sync_method)}
          </li>
        ))}
        {!groups.length ? <li className="muted">No multicam groups yet.</li> : null}
      </ul>

      {log ? <pre className="log-block">{log}</pre> : null}
    </div>
  );
}

import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  getActiveProjectId,
  importTelemetry,
  listAssets,
  listCameraAngles,
  listMotorsportSessions,
  listProjects,
  listTelemetry,
  motorsportStatus,
  planMotorsport,
  planTelemetryOverlays,
  setActiveProjectId,
  tagCameraAngle,
  type Asset,
  type Project,
} from "@/lib/api";

const TAGS = [
  "action",
  "helmet",
  "onboard",
  "trackside",
  "phone",
  "dslr",
  "drone",
] as const;

export function MotorsportPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState(getActiveProjectId() ?? "");
  const [assets, setAssets] = useState<Asset[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [tagAsset, setTagAsset] = useState("");
  const [tag, setTag] = useState<(typeof TAGS)[number]>("onboard");
  const [angles, setAngles] = useState<Array<Record<string, unknown>>>([]);
  const [presetId, setPresetId] = useState("motorsport_highlight");
  const [raceTitle, setRaceTitle] = useState("");
  const [vehicleMake, setVehicleMake] = useState("");
  const [vehicleModel, setVehicleModel] = useState("");
  const [telemetryPath, setTelemetryPath] = useState("");
  const [attested, setAttested] = useState(false);
  const [telemetry, setTelemetry] = useState<Array<Record<string, unknown>>>([]);
  const [status, setStatus] = useState<Record<string, unknown> | null>(null);
  const [overlayNote, setOverlayNote] = useState<string | null>(null);
  const [telemetryMissing, setTelemetryMissing] = useState(false);
  const [enableSlowmo, setEnableSlowmo] = useState(true);
  const [highFpsSpeed, setHighFpsSpeed] = useState("0.4");
  const [log, setLog] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    void motorsportStatus().then(setStatus).catch(() => setStatus(null));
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
      if (videos[0]) setTagAsset(videos[0].id);
    });
    void listCameraAngles(projectId).then(setAngles);
    void listTelemetry(projectId).then(setTelemetry);
    void planTelemetryOverlays(projectId, {}).then((o) => {
      const missing = Boolean(o.missing_telemetry);
      setTelemetryMissing(missing);
      setOverlayNote(
        missing
          ? `Telemetry unavailable — ${String(o.note)}. Speed/RPM/lap/map overlays will not be fabricated.`
          : `Overlays ready (user data only): ${JSON.stringify(o.overlays)}`,
      );
    });
  }, [projectId]);

  function toggleAsset(id: string) {
    setSelected((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id],
    );
  }

  async function onTag() {
    if (!projectId || !tagAsset) return;
    setBusy(true);
    try {
      await tagCameraAngle(projectId, { asset_id: tagAsset, tag });
      setAngles(await listCameraAngles(projectId));
      setLog(`Tagged ${tagAsset} as ${tag}`);
    } catch (err) {
      setLog(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  async function onImportTelemetry() {
    if (!projectId || !telemetryPath) return;
    setBusy(true);
    try {
      const result = await importTelemetry(projectId, {
        path: telemetryPath,
        owner_attested: attested,
      });
      setLog(JSON.stringify(result, null, 2));
      setTelemetry(await listTelemetry(projectId));
      const overlays = await planTelemetryOverlays(projectId, {
        telemetry_id: String((result.source as { id: string }).id),
        vehicle_info: {
          ...(vehicleMake ? { make: vehicleMake } : {}),
          ...(vehicleModel ? { model: vehicleModel } : {}),
        },
        race_title: raceTitle || undefined,
      });
      setOverlayNote(JSON.stringify(overlays, null, 2));
    } catch (err) {
      setLog(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  async function onPlan() {
    if (!projectId || !selected.length) return;
    setBusy(true);
    try {
      const highSpeed = Number(highFpsSpeed);
      const result = await planMotorsport(projectId, {
        asset_ids: selected,
        preset_id: presetId,
        race_title: raceTitle || undefined,
        vehicle_info: {
          ...(vehicleMake ? { make: vehicleMake } : {}),
          ...(vehicleModel ? { model: vehicleModel } : {}),
        },
        telemetry_id: telemetry[0] ? String(telemetry[0].id) : undefined,
        enable_slowmo: enableSlowmo,
        speed_ramp_overrides: Number.isFinite(highSpeed)
          ? { high_fps_speed: highSpeed }
          : undefined,
        enable_vehicle_tracking: true,
      });
      setLog(JSON.stringify(result.plan ?? result, null, 2));
      await listMotorsportSessions(projectId);
    } catch (err) {
      setLog(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="panel">
      <h2>Motorsport / Automotive</h2>
      <p className="muted">
        Camera-aware highlight planning, engine-first audio prefs, frame-rate
        slow-mo, and overlays only from user telemetry — never invented numbers.
      </p>

      {status ? (
        <div className="stub-note" role="status">
          Presets: {JSON.stringify(status.presets)}. Telemetry fabricates
          numbers: {String((status.telemetry as { fabricates_numbers?: boolean })?.fabricates_numbers)}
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
          Preset
          <select value={presetId} onChange={(e) => setPresetId(e.target.value)}>
            <option value="motorsport_highlight">motorsport_highlight</option>
            <option value="motorsport_cinematic">motorsport_cinematic</option>
            <option value="automotive_cinematic">automotive_cinematic</option>
          </select>
        </label>
        <label>
          Race title (optional user fact)
          <input value={raceTitle} onChange={(e) => setRaceTitle(e.target.value)} />
        </label>
        <label>
          Vehicle make (optional)
          <input value={vehicleMake} onChange={(e) => setVehicleMake(e.target.value)} />
        </label>
        <label>
          Vehicle model (optional)
          <input value={vehicleModel} onChange={(e) => setVehicleModel(e.target.value)} />
        </label>
      </div>

      <h3 style={{ marginTop: "1rem" }}>Camera tags</h3>
      <div className="form-stack">
        <label>
          Asset
          <select value={tagAsset} onChange={(e) => setTagAsset(e.target.value)}>
            {assets.map((a) => (
              <option key={a.id} value={a.id}>
                {a.filename || a.id}
              </option>
            ))}
          </select>
        </label>
        <label>
          Tag
          <select value={tag} onChange={(e) => setTag(e.target.value as (typeof TAGS)[number])}>
            {TAGS.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className="btn-row" style={{ marginTop: "0.5rem" }}>
        <button type="button" className="btn" disabled={busy || !tagAsset} onClick={() => void onTag()}>
          Tag camera
        </button>
      </div>
      <ul className="list-plain">
        {angles.map((a) => (
          <li key={String(a.id)}>
            {String(a.asset_id)} → <strong>{String(a.tag)}</strong>
          </li>
        ))}
      </ul>

      <h3 style={{ marginTop: "1rem" }}>Assets for plan</h3>
      <ul className="list-plain">
        {assets.map((a) => (
          <li key={a.id}>
            <label style={{ display: "flex", gap: "0.5rem" }}>
              <input
                type="checkbox"
                checked={selected.includes(a.id)}
                onChange={() => toggleAsset(a.id)}
              />
              {a.filename || a.id} {a.fps ? `· ${a.fps} fps` : ""}
            </label>
          </li>
        ))}
      </ul>

      <h3 style={{ marginTop: "1rem" }}>Speed ramps</h3>
      <p className="muted">
        Frame-rate-aware slow-mo (≥48 fps) and gentle ramps (≥30 fps). Configurable per plan.
      </p>
      <div className="form-stack">
        <label style={{ display: "flex", gap: "0.5rem" }}>
          <input
            type="checkbox"
            checked={enableSlowmo}
            onChange={(e) => setEnableSlowmo(e.target.checked)}
          />
          Enable frame-rate-aware slow-mo / speed ramps
        </label>
        <label>
          High-fps slow-mo speed (e.g. 0.35–0.5)
          <input
            value={highFpsSpeed}
            onChange={(e) => setHighFpsSpeed(e.target.value)}
            disabled={!enableSlowmo}
          />
        </label>
      </div>

      <h3 style={{ marginTop: "1rem" }}>Telemetry (user-supplied)</h3>
      <p className="muted">
        CSV/JSON with time/speed/rpm/lap/lat/lon. Missing overlays stay unavailable —
        numbers are never invented.
      </p>
      {telemetryMissing ? (
        <div className="stub-note" role="status">
          Telemetry unavailable — lap timer, speed, RPM, and track map overlays disabled until
          you import attested CSV/JSON.
        </div>
      ) : null}
      {overlayNote ? <pre className="log-block">{overlayNote}</pre> : null}
      <div className="form-stack">
        <label>
          Telemetry path
          <input
            value={telemetryPath}
            onChange={(e) => setTelemetryPath(e.target.value)}
            placeholder="/path/to/telemetry.csv"
          />
        </label>
      </div>
      <label style={{ display: "flex", gap: "0.5rem", marginTop: "0.5rem" }}>
        <input
          type="checkbox"
          checked={attested}
          onChange={(e) => setAttested(e.target.checked)}
        />
        I own or am licensed to use this telemetry (required)
      </label>
      <div className="btn-row" style={{ marginTop: "0.75rem" }}>
        <button
          type="button"
          className="btn"
          disabled={busy || !telemetryPath}
          onClick={() => void onImportTelemetry()}
        >
          Import telemetry
        </button>
        <button
          type="button"
          className="btn primary"
          disabled={busy || !selected.length}
          onClick={() => void onPlan()}
        >
          Build motorsport plan
        </button>
        <Link to="/multicam" className="btn">
          Multicam
        </Link>
      </div>

      {log ? <pre className="log-block">{log}</pre> : null}
    </div>
  );
}

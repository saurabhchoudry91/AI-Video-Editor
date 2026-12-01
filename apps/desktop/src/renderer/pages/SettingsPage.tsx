import { useEffect, useState } from "react";
import { fetchJson, type HardwareResponse } from "@/lib/api";

function formatBytes(n: number): string {
  const units = ["B", "KB", "MB", "GB", "TB"];
  let v = n;
  let i = 0;
  while (v >= 1024 && i < units.length - 1) {
    v /= 1024;
    i += 1;
  }
  return `${v.toFixed(i === 0 ? 0 : 1)} ${units[i]}`;
}

export function SettingsPage() {
  const [hw, setHw] = useState<HardwareResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const data = await fetchJson<HardwareResponse>("/hardware");
        if (!cancelled) {
          setHw(data);
          setError(null);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "failed");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <>
      <div className="panel">
        <h2>Settings</h2>
        <p>
          Phase 1 exposes hardware and toolchain detection only. Preferences,
          credentials vault, and AI provider setup land in later phases.
        </p>
        <div className="stub-note" role="status" style={{ marginTop: "0.75rem" }}>
          Preference editors are not implemented yet. No settings can be saved
          in this build.
        </div>
      </div>

      <div className="panel">
        <h2>Hardware & toolchain</h2>
        {loading ? <p className="muted">Detecting…</p> : null}
        {error ? (
          <p className="muted">
            Could not reach local API (<span className="mono">{error}</span>).
          </p>
        ) : null}
        {hw ? (
          <div className="grid-2" style={{ marginTop: "0.85rem" }}>
            <div className="metric">
              <div className="label">Platform</div>
              <div className="value">
                {hw.platform.system} {hw.platform.release} ({hw.platform.machine})
              </div>
              <div className="muted mono">Python {hw.platform.python}</div>
            </div>
            <div className="metric">
              <div className="label">CPU</div>
              <div className="value">
                {hw.cpu.logical_cores ?? "?"} logical / {hw.cpu.physical_cores ?? "?"} physical
              </div>
              <div className="muted">{hw.cpu.model || "model unknown"}</div>
            </div>
            <div className="metric">
              <div className="label">Memory</div>
              <div className="value">
                {formatBytes(hw.memory.available_bytes)} free /{" "}
                {formatBytes(hw.memory.total_bytes)}
              </div>
              <div className="muted">{hw.memory.used_percent}% used</div>
            </div>
            <div className="metric">
              <div className="label">Disk ({hw.disk.path})</div>
              <div className="value">{formatBytes(hw.disk.free_bytes)} free</div>
              <div className="muted">
                {formatBytes(hw.disk.total_bytes)} total
                {hw.disk.used_percent != null ? ` · ${hw.disk.used_percent}% used` : ""}
              </div>
            </div>
            <div className="metric">
              <div className="label">FFmpeg</div>
              <div className="value">{hw.ffmpeg.available ? "Available" : "Missing"}</div>
              <div className="muted mono">{hw.ffmpeg.version ?? hw.ffmpeg.path ?? "—"}</div>
            </div>
            <div className="metric">
              <div className="label">FFprobe</div>
              <div className="value">{hw.ffprobe.available ? "Available" : "Missing"}</div>
              <div className="muted mono">{hw.ffprobe.version ?? hw.ffprobe.path ?? "—"}</div>
            </div>
            <div className="metric" style={{ gridColumn: "1 / -1" }}>
              <div className="label">GPU</div>
              {hw.gpu.length === 0 ? (
                <div className="value">None detected</div>
              ) : (
                <ul className="list-plain">
                  {hw.gpu.map((g, idx) => (
                    <li key={`${g.name}-${idx}`}>
                      <strong>{g.name}</strong>
                      {g.vendor ? ` · ${g.vendor}` : ""}
                      {g.memory_mb != null ? ` · ${g.memory_mb} MB` : ""}
                      {g.driver ? ` · driver ${g.driver}` : ""}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        ) : null}
      </div>
    </>
  );
}

import { useEffect, useState } from "react";
import {
  fetchJson,
  firstLaunchDiagnostics,
  getConnectivity,
  listProviders,
  optimizeCleanup,
  optimizeDiagnostics,
  setProviderFlags,
  type ConnectivityResponse,
  type FirstLaunchDiagnostics,
  type HardwareResponse,
} from "@/lib/api";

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
  const [providers, setProviders] = useState<
    Array<{
      id: string;
      label: string;
      available: boolean;
      requires_consent: boolean;
      status?: string;
    }>
  >([]);
  const [limits, setLimits] = useState<string>("");
  const [providerMsg, setProviderMsg] = useState<string | null>(null);
  const [diag, setDiag] = useState<Record<string, unknown> | null>(null);
  const [cleanupLog, setCleanupLog] = useState<string | null>(null);
  const [firstLaunch, setFirstLaunch] = useState<FirstLaunchDiagnostics | null>(
    null,
  );
  const [connectivity, setConnectivity] = useState<ConnectivityResponse | null>(
    null,
  );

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
    void listProviders()
      .then((p) => {
        if (!cancelled) {
          setProviders(p.providers);
          setLimits(p.offline_limits);
        }
      })
      .catch(() => undefined);
    void optimizeDiagnostics()
      .then((d) => {
        if (!cancelled) setDiag(d);
      })
      .catch(() => undefined);
    void firstLaunchDiagnostics()
      .then((d) => {
        if (!cancelled) setFirstLaunch(d);
      })
      .catch(() => undefined);
    void getConnectivity()
      .then((c) => {
        if (!cancelled) setConnectivity(c);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <>
      <div className="panel">
        <h2>Settings</h2>
        <p className="muted">
          Hardware detection plus AI provider flags. API keys are never stored in
          source or logs — use environment / OS secure storage later. Create
          project and local edit never require internet.
        </p>
      </div>

      <div className="panel">
        <h2>Connectivity</h2>
        <p className="muted">
          Local API stays on this PC. When the PC has internet, optional cloud
          stubs can be marked online — still consent-gated; offline rule-based
          Director remains the default.
        </p>
        {connectivity ? (
          <ul className="list-plain">
            <li>
              Internet:{" "}
              <strong>{connectivity.online ? "online" : "offline"}</strong>
              {connectivity.latency_ms != null
                ? ` · ${connectivity.latency_ms} ms probe`
                : ""}
            </li>
            <li className="muted">{connectivity.message}</li>
          </ul>
        ) : (
          <p className="muted">Checking reachability…</p>
        )}
      </div>

      <div className="panel">
        <h2>AI Providers</h2>
        <p className="muted">{limits}</p>
        <table className="data-table">
          <thead>
            <tr>
              <th>Provider</th>
              <th>Available</th>
              <th>Consent</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {providers.map((p) => (
              <tr key={p.id}>
                <td>
                  {p.label}
                  {p.status ? <div className="muted mono">{p.status}</div> : null}
                </td>
                <td>{p.available ? "yes" : "no"}</td>
                <td>{p.requires_consent ? "required for cloud" : "n/a"}</td>
                <td>
                  {p.id === "rule_based" ? (
                    <span className="muted">Always on</span>
                  ) : (
                    <div className="btn-row wrap">
                      <button
                        type="button"
                        className="btn small"
                        onClick={() =>
                          void setProviderFlags(p.id, {
                            enabled: false,
                            consent_external: p.requires_consent,
                          }).then(() =>
                            setProviderMsg(`${p.id}: flags saved (disabled)`),
                          )
                        }
                      >
                        Save flags
                      </button>
                    </div>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="stub-note" style={{ marginTop: "0.75rem" }}>
          Credential vault UI: Not implemented yet. Set{" "}
          <span className="mono">AVSP_OPENAI_API_KEY</span> /{" "}
          <span className="mono">AVSP_ANTHROPIC_API_KEY</span> only in the
          environment if experimenting — cloud strategy execution remains stubbed.
        </div>
        {providerMsg ? <p className="muted">{providerMsg}</p> : null}
      </div>

      <div className="panel">
        <h2>First-launch diagnostics</h2>
        <p className="muted">
          Health, FFmpeg, disk headroom, GPU detect, and Python dependency
          imports — used after Windows install smoke tests.
        </p>
        {firstLaunch ? (
          <>
            <p>
              Status: <span className="mono">{firstLaunch.status}</span> —{" "}
              {firstLaunch.summary}
            </p>
            <ul className="list-plain">
              {Object.values(firstLaunch.checks).map((c) => (
                <li key={c.id ?? c.message}>
                  <span className="mono">{c.id ?? "?"}</span>: {c.status}
                  {c.message ? ` — ${c.message}` : ""}
                </li>
              ))}
            </ul>
            <p className="muted">Recommendations</p>
            <ul className="list-plain">
              {firstLaunch.recommendations.map((tip) => (
                <li key={tip}>{tip}</li>
              ))}
            </ul>
            <button
              type="button"
              className="btn"
              style={{ marginTop: "0.5rem" }}
              onClick={() =>
                void firstLaunchDiagnostics().then(setFirstLaunch)
              }
            >
              Re-run diagnostics
            </button>
          </>
        ) : (
          <p className="muted">Waiting for local API…</p>
        )}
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
                {hw.cpu.logical_cores ?? "?"} logical / {hw.cpu.physical_cores ?? "?"}{" "}
                physical
              </div>
            </div>
            <div className="metric">
              <div className="label">Memory</div>
              <div className="value">
                {formatBytes(hw.memory.available_bytes)} free /{" "}
                {formatBytes(hw.memory.total_bytes)}
              </div>
            </div>
            <div className="metric">
              <div className="label">FFmpeg</div>
              <div className="value">{hw.ffmpeg.available ? "Available" : "Missing"}</div>
              <div className="muted mono">{hw.ffmpeg.version ?? "—"}</div>
            </div>
          </div>
        ) : null}
      </div>

      <div className="panel">
        <h2>Performance diagnostics</h2>
        <p className="muted">
          Preferred encoder, concurrency, and safe cache cleanup (never deletes
          originals or exports).
        </p>
        {diag ? (
          <pre className="log-block">
            {JSON.stringify(
              {
                preferred_encoder: diag.preferred_encoder,
                concurrency: diag.concurrency,
                encoders: diag.encoders,
                paths: diag.paths,
                cleanup_policy: diag.cleanup_policy,
              },
              null,
              2,
            )}
          </pre>
        ) : (
          <p className="muted">Loading diagnostics…</p>
        )}
        <div className="btn-row" style={{ marginTop: "0.75rem" }}>
          <button
            type="button"
            className="btn"
            onClick={() =>
              void optimizeCleanup({ dry_run: true }).then((r) =>
                setCleanupLog(JSON.stringify(r, null, 2)),
              )
            }
          >
            Preview cache cleanup
          </button>
          <button
            type="button"
            className="btn"
            onClick={() =>
              void optimizeCleanup({ dry_run: false }).then((r) =>
                setCleanupLog(JSON.stringify(r, null, 2)),
              )
            }
          >
            Run cache cleanup
          </button>
        </div>
        {cleanupLog ? <pre className="log-block">{cleanupLog}</pre> : null}
      </div>
    </>
  );
}

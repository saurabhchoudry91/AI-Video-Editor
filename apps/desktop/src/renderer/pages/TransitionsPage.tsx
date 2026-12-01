import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { beatSyncCuts, fetchTransitionCatalog } from "@/lib/api";

export function TransitionsPage() {
  const [catalog, setCatalog] = useState<{
    transitions: Array<Record<string, unknown>>;
    default_intensity: string;
    note: string;
  } | null>(null);
  const [intensity, setIntensity] = useState("subtle");
  const [montage, setMontage] = useState(false);
  const [log, setLog] = useState<string | null>(null);

  useEffect(() => {
    void fetchTransitionCatalog()
      .then(setCatalog)
      .catch(() => setCatalog(null));
  }, []);

  async function demoBeatSync() {
    setLog("Snapping demo cuts…");
    try {
      const body = await beatSyncCuts({
        cut_times_ms: [1000, 2500, 4100, 6000],
        beats: [
          { time_ms: 0, index: 0 },
          { time_ms: 500, index: 1 },
          { time_ms: 1000, index: 2 },
          { time_ms: 1500, index: 3 },
          { time_ms: 2000, index: 4 },
          { time_ms: 2500, index: 5 },
          { time_ms: 3000, index: 6 },
          { time_ms: 4000, index: 7 },
          { time_ms: 4500, index: 8 },
          { time_ms: 6000, index: 9 },
        ],
        montage,
        transition_kind: montage ? "whip" : "cut",
        intensity,
      });
      setLog(JSON.stringify(body, null, 2));
    } catch (err) {
      setLog(err instanceof Error ? err.message : String(err));
    }
  }

  const filtered =
    catalog?.transitions.filter(
      (t) => t.intensity === intensity || t.kind === "cut",
    ) ?? [];

  return (
    <div className="panel">
      <h2>Transitions</h2>
      <p className="muted">
        Cut-first defaults. Advanced whip / blur / fade variants with intensity
        subtle · moderate · aggressive — defaults restrained.
      </p>

      {catalog ? (
        <p className="muted">
          Default intensity: <strong>{catalog.default_intensity}</strong>.{" "}
          {catalog.note}
        </p>
      ) : (
        <p className="muted">Loading catalog…</p>
      )}

      <label>
        Intensity
        <select
          value={intensity}
          onChange={(e) => setIntensity(e.target.value)}
          style={{ marginLeft: "0.5rem" }}
        >
          <option value="subtle">subtle</option>
          <option value="moderate">moderate</option>
          <option value="aggressive">aggressive</option>
        </select>
      </label>

      <ul className="list-plain" style={{ marginTop: "0.85rem" }}>
        {filtered.map((t) => (
          <li key={`${String(t.kind)}-${String(t.intensity)}`}>
            <strong>{String(t.kind)}</strong> @ {String(t.intensity)} —{" "}
            {String(t.duration_ms)}ms · {String(t.reason)}
          </li>
        ))}
      </ul>

      <label style={{ display: "flex", gap: "0.5rem", marginTop: "1rem" }}>
        <input
          type="checkbox"
          checked={montage}
          onChange={(e) => setMontage(e.target.checked)}
        />
        Montage / music preset (allows soft beat-aligned transitions)
      </label>

      <div className="btn-row" style={{ marginTop: "0.85rem" }}>
        <button
          type="button"
          className="btn primary"
          onClick={() => void demoBeatSync()}
        >
          Demo beat-sync cuts
        </button>
        <Link to="/audio" className="btn">
          Music / SFX
        </Link>
        <Link to="/auto-edit" className="btn">
          Auto Edit
        </Link>
      </div>

      {log ? <pre className="log-block">{log}</pre> : null}
    </div>
  );
}

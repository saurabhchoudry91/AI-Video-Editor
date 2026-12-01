import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { fetchAudioTargets } from "@/lib/api";

export function AudioPage() {
  const [targets, setTargets] = useState<Record<string, unknown> | null>(null);

  useEffect(() => {
    void fetchAudioTargets().then(setTargets).catch(() => setTargets(null));
  }, []);

  return (
    <div className="panel">
      <h2>Audio</h2>
      <p className="muted">
        Social loudness preset targets ~−14 LUFS / −1 dBTP via FFmpeg loudnorm on
        Auto Edit render. Fades apply with fade/crossfade transitions. Music
        ducking mixes a user-provided / licensed music asset under dialogue.
      </p>
      {targets ? (
        <pre className="log-block">{JSON.stringify(targets, null, 2)}</pre>
      ) : (
        <p className="muted">Loading targets…</p>
      )}
      <div className="stub-note" style={{ marginTop: "0.85rem" }}>
        Multi-track mixer UI / stem export: Not implemented yet. Configure ducking
        by setting <span className="mono">music_asset_id</span> on an edit
        decision via API, then render from{" "}
        <Link to="/auto-edit">Auto Edit</Link>.
      </div>
    </div>
  );
}

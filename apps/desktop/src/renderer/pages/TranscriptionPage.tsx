import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { transcriptionStatus } from "@/lib/api";

export function TranscriptionPage() {
  const [status, setStatus] = useState<{
    available: boolean;
    message: string | null;
    engine: string | null;
  } | null>(null);

  useEffect(() => {
    void transcriptionStatus()
      .then(setStatus)
      .catch((err) =>
        setStatus({
          available: false,
          message: String(err),
          engine: null,
        }),
      );
  }, []);

  return (
    <div className="panel">
      <h2>Transcription</h2>
      <p className="muted">
        Local Faster-Whisper integration. Run jobs from the Media Library on
        video/audio assets.
      </p>
      {status == null ? (
        <p className="muted">Checking engine…</p>
      ) : status.available ? (
        <div className="stub-note" style={{ borderLeftColor: "var(--ok)" }}>
          Available via {status.engine}. Use{" "}
          <Link to="/media">Media Library → Transcribe</Link>.
        </div>
      ) : (
        <div className="stub-note" role="status">
          Not available
          {status.message ? ` — ${status.message}` : ""}. Interface is ready;
          install faster-whisper into apps/api/.venv to enable.
        </div>
      )}
    </div>
  );
}

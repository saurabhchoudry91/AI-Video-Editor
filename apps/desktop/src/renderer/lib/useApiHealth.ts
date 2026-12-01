import { useEffect, useState } from "react";
import { fetchJson, type HealthResponse } from "@/lib/api";

export type HealthState =
  | { status: "loading"; version?: undefined; error?: undefined }
  | { status: "ok"; version: string; error?: undefined }
  | { status: "error"; version?: undefined; error: string };

export function useApiHealth(pollMs = 5000): HealthState {
  const [state, setState] = useState<HealthState>({ status: "loading" });

  useEffect(() => {
    let cancelled = false;

    async function tick() {
      try {
        const data = await fetchJson<HealthResponse>("/health");
        if (!cancelled) {
          setState({ status: "ok", version: data.version });
        }
      } catch (err) {
        if (!cancelled) {
          setState({
            status: "error",
            error: err instanceof Error ? err.message : "unreachable",
          });
        }
      }
    }

    void tick();
    const id = window.setInterval(() => void tick(), pollMs);
    return () => {
      cancelled = true;
      window.clearInterval(id);
    };
  }, [pollMs]);

  return state;
}

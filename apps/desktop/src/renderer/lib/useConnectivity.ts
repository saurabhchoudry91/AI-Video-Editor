import { useEffect, useState } from "react";
import { getConnectivity, type ConnectivityResponse } from "@/lib/api";

export type ConnectivityState =
  | { status: "loading"; online?: undefined; message?: undefined }
  | { status: "online"; online: true; message?: string; latency_ms?: number | null }
  | { status: "offline"; online: false; message?: string }
  | { status: "unknown"; online?: undefined; message: string };

export function useConnectivity(pollMs = 30_000): ConnectivityState {
  const [state, setState] = useState<ConnectivityState>({ status: "loading" });

  useEffect(() => {
    let cancelled = false;

    async function tick() {
      try {
        const data: ConnectivityResponse = await getConnectivity();
        if (cancelled) return;
        if (data.online) {
          setState({
            status: "online",
            online: true,
            message: data.message,
            latency_ms: data.latency_ms,
          });
        } else {
          setState({
            status: "offline",
            online: false,
            message: data.message,
          });
        }
      } catch (err) {
        if (!cancelled) {
          setState({
            status: "unknown",
            message: err instanceof Error ? err.message : "unreachable",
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

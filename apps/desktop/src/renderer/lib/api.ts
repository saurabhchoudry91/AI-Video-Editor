const DEFAULT_BASE = "http://127.0.0.1:8787";

export function apiBaseUrl(): string {
  return window.avsp?.apiBaseUrl ?? DEFAULT_BASE;
}

export async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${apiBaseUrl()}${path}`, {
    ...init,
    headers: {
      Accept: "application/json",
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    throw new Error(`${res.status} ${res.statusText}`);
  }
  return (await res.json()) as T;
}

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  schema_version: number;
}

export interface HardwareResponse {
  platform: {
    system: string;
    release: string;
    machine: string;
    python: string;
  };
  cpu: {
    physical_cores: number | null;
    logical_cores: number | null;
    model: string | null;
    freq_mhz: number | null;
  };
  memory: {
    total_bytes: number;
    available_bytes: number;
    used_percent: number;
  };
  disk: {
    path: string;
    total_bytes: number;
    free_bytes: number;
    used_percent: number | null;
  };
  gpu: Array<{
    vendor: string;
    name: string;
    memory_mb: number | null;
    driver: string | null;
  }>;
  ffmpeg: { available: boolean; path: string | null; version: string | null };
  ffprobe: { available: boolean; path: string | null; version: string | null };
}

const DEFAULT_BASE = "http://127.0.0.1:8787";

export function apiBaseUrl(): string {
  return window.avsp?.apiBaseUrl ?? DEFAULT_BASE;
}

export async function fetchJson<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {
  const res = await fetch(`${apiBaseUrl()}${path}`, {
    ...init,
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try {
      const body = (await res.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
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

export interface Project {
  id: string;
  name: string;
  status: string;
  root_path: string | null;
  created_at: string;
  updated_at: string;
}

export interface Asset {
  id: string;
  project_id: string;
  path: string;
  kind: string;
  filename: string | null;
  duration_ms: number | null;
  width: number | null;
  height: number | null;
  fps: number | null;
  codec_video: string | null;
  codec_audio: string | null;
  proxy_status: string | null;
  proxy_path: string | null;
}

export interface Job {
  id: string;
  type: string;
  status: string;
  progress: number;
  message: string | null;
  project_id: string | null;
  asset_id: string | null;
}

export interface ExportRecord {
  id: string;
  project_id: string;
  output_path: string;
  status: string;
  message: string | null;
}

const PROJECT_KEY = "avsp.activeProjectId";

export function getActiveProjectId(): string | null {
  return localStorage.getItem(PROJECT_KEY);
}

export function setActiveProjectId(id: string): void {
  localStorage.setItem(PROJECT_KEY, id);
}

export async function listProjects(): Promise<Project[]> {
  const data = await fetchJson<{ projects: Project[] }>("/projects");
  return data.projects;
}

export async function createProject(name: string): Promise<Project> {
  const data = await fetchJson<{ project: Project }>("/projects", {
    method: "POST",
    body: JSON.stringify({ name }),
  });
  setActiveProjectId(data.project.id);
  return data.project;
}

export async function importPaths(
  projectId: string,
  paths: string[],
): Promise<{ imported: Asset[]; errors: Array<{ path: string; error: string }> }> {
  return fetchJson(`/projects/${projectId}/import`, {
    method: "POST",
    body: JSON.stringify({ paths }),
  });
}

export async function listAssets(projectId: string): Promise<Asset[]> {
  const data = await fetchJson<{ assets: Asset[] }>(
    `/projects/${projectId}/assets`,
  );
  return data.assets;
}

export async function listExports(projectId: string): Promise<ExportRecord[]> {
  const data = await fetchJson<{ exports: ExportRecord[] }>(
    `/projects/${projectId}/exports`,
  );
  return data.exports;
}

export async function startExport(
  projectId: string,
  assetIds?: string[],
): Promise<{ job?: Job; export?: ExportRecord }> {
  return fetchJson(`/projects/${projectId}/export`, {
    method: "POST",
    body: JSON.stringify({ asset_ids: assetIds, sync: false }),
  });
}

export async function enqueueProxy(assetId: string): Promise<Job> {
  const data = await fetchJson<{ job: Job }>(`/assets/${assetId}/proxy`, {
    method: "POST",
  });
  return data.job;
}

export async function enqueueScenes(assetId: string): Promise<Job> {
  const data = await fetchJson<{ job: Job }>(`/assets/${assetId}/scenes`, {
    method: "POST",
  });
  return data.job;
}

export async function enqueueTranscribe(assetId: string): Promise<Job> {
  const data = await fetchJson<{ job: Job }>(`/assets/${assetId}/transcribe`, {
    method: "POST",
  });
  return data.job;
}

export async function transcriptionStatus(): Promise<{
  available: boolean;
  message: string | null;
  engine: string | null;
}> {
  return fetchJson("/transcription/status");
}

export async function getJob(jobId: string): Promise<{ job: Job }> {
  return fetchJson(`/jobs/${jobId}`);
}

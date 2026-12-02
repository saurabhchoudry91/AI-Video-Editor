const DEFAULT_BASE = "http://127.0.0.1:8787";

export function apiBaseUrl(): string {
  return window.avsp?.apiBaseUrl ?? DEFAULT_BASE;
}

function recoveryHint(): string {
  const platform =
    typeof window !== "undefined" ? window.avsp?.platform : undefined;
  if (platform === "win32") {
    return (
      "Quit and relaunch the app (first start can take a minute). " +
      "If it persists: free port 8787, then reinstall from the latest " +
      "GitHub Actions artifact windows-nsis-installer, or run scripts\\dev-api.ps1."
    );
  }
  return "Start it with ./scripts/dev-api.sh or relaunch the desktop app.";
}

function formatNetworkError(url: string, err: unknown): Error {
  const base =
    err instanceof Error && err.message
      ? err.message
      : "Failed to fetch";
  // Chromium's opaque TypeError("Failed to fetch") usually means the API is
  // down, blocked by CORS/CSP, or the host resolved to an unreachable address.
  return new Error(
    `${base} (${url}). Is the local API running at ${apiBaseUrl()}? ` +
      recoveryHint(),
  );
}

export async function fetchJson<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {
  const url = `${apiBaseUrl()}${path}`;
  const headers = new Headers(init?.headers);
  if (!headers.has("Accept")) {
    headers.set("Accept", "application/json");
  }
  // Only set JSON Content-Type when sending a body — avoids CORS preflight on
  // simple GETs (health poll) while still supporting POST/PATCH JSON bodies.
  if (init?.body !== undefined && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  let res: Response;
  try {
    res = await fetch(url, {
      ...init,
      headers,
    });
  } catch (err) {
    throw formatNetworkError(url, err);
  }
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

export interface ConnectivityResponse {
  online: boolean;
  status: string;
  checked_at?: string;
  latency_ms?: number | null;
  probe_url?: string | null;
  message?: string;
  offline_first?: boolean;
}

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  schema_version: number;
  mode?: string;
  connectivity?: ConnectivityResponse;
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
  asset_count?: number;
  video_count?: number;
  export_count?: number;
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

export async function updateProject(
  projectId: string,
  body: { name?: string; status?: string; root_path?: string | null },
): Promise<Project> {
  const data = await fetchJson<{ project: Project }>(`/projects/${projectId}`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
  return data.project;
}

export function assetFileUrl(assetId: string, preferProxy = true): string {
  const q = preferProxy ? "?prefer_proxy=true" : "?prefer_proxy=false";
  return `${apiBaseUrl()}/assets/${assetId}/file${q}`;
}

export function exportFileUrl(exportId: string): string {
  return `${apiBaseUrl()}/exports/${exportId}/file`;
}

export function motionRenderFileUrl(renderId: string): string {
  return `${apiBaseUrl()}/motion/renders/${renderId}/file`;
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

export interface EditDecision {
  id: string;
  project_id: string;
  asset_id: string;
  status: string;
  transition: string;
  colour_preset: string;
  edl_json: string;
  flags_json: string | null;
}

export async function createAutoEdit(
  projectId: string,
  body: {
    asset_id: string;
    transition?: string;
    colour_preset?: string;
    burn_captions?: boolean;
    soft_captions?: boolean;
    music_asset_id?: string | null;
    export_aspect?: string | null;
    platform?: string | null;
    target_lufs?: number;
    target_tp?: number;
    ducking_db?: number;
    protect_speech?: boolean;
    sync?: boolean;
  },
): Promise<{
  decision: EditDecision;
  edl: {
    segments: Array<{ start_ms: number; end_ms: number }>;
    export_aspect?: string | null;
    platform?: string | null;
  };
  flags: Array<{ type: string; message?: string }>;
}> {
  return fetchJson(`/projects/${projectId}/auto-edit`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function listEditDecisions(
  projectId: string,
): Promise<EditDecision[]> {
  const data = await fetchJson<{ decisions: EditDecision[] }>(
    `/projects/${projectId}/edit-decisions`,
  );
  return data.decisions;
}

export async function renderEditDecision(
  decisionId: string,
  sync = true,
): Promise<{
  export: ExportRecord;
  probe: {
    duration_ms: number | null;
    width?: number | null;
    height?: number | null;
  };
  grade: { id: string };
  export_aspect?: string | null;
}> {
  return fetchJson(
    `/edit-decisions/${decisionId}/render?sync=${sync ? "true" : "false"}`,
    { method: "POST" },
  );
}

export async function buildCaptions(
  assetId: string,
  language = "en",
): Promise<{ preview: string; font_note: string; caption: { path: string } }> {
  return fetchJson(`/assets/${assetId}/captions`, {
    method: "POST",
    body: JSON.stringify({ language }),
  });
}

export async function listCaptions(
  assetId: string,
): Promise<Array<{ id: string; path: string; language: string }>> {
  const data = await fetchJson<{
    captions: Array<{ id: string; path: string; language: string }>;
  }>(`/assets/${assetId}/captions`);
  return data.captions;
}

export async function fetchColourPresets(): Promise<
  Array<{
    id: string;
    label: string;
    brightness: number;
    contrast: number;
    saturation: number;
    temperature: number;
  }>
> {
  const data = await fetchJson<{
    presets: Array<{
      id: string;
      label: string;
      brightness: number;
      contrast: number;
      saturation: number;
      temperature: number;
    }>;
  }>("/colour/presets");
  return data.presets;
}

export async function previewColour(body: {
  preset: string;
  brightness: number;
  contrast: number;
  saturation: number;
  temperature: number;
}): Promise<Record<string, unknown>> {
  const data = await fetchJson<{ grade: Record<string, unknown> }>(
    "/colour/preview",
    { method: "POST", body: JSON.stringify(body) },
  );
  return data.grade;
}

export async function fetchAudioTargets(): Promise<Record<string, unknown>> {
  return fetchJson("/audio/targets");
}

export async function listPresets(): Promise<{
  builtin: Array<{ id: string; name: string }>;
  custom: Array<{ id: string; name: string }>;
}> {
  return fetchJson("/presets");
}

export async function createDirectorPlan(
  projectId: string,
  body: {
    asset_id: string;
    preset_id: string;
    platform?: string;
    style_notes?: string;
    provider?: string;
    consent_external?: boolean;
    sync?: boolean;
  },
): Promise<{
  plan: { id: string; provider: string };
  edl: {
    clips: unknown[];
    provider: string;
    global_colour: { preset: string };
  };
  strategy: { narrative?: string };
}> {
  return fetchJson(`/projects/${projectId}/director/plan`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function listDirectorPlans(
  projectId: string,
): Promise<Array<{ id: string; preset_id: string | null; provider: string }>> {
  const data = await fetchJson<{
    plans: Array<{ id: string; preset_id: string | null; provider: string }>;
  }>(`/projects/${projectId}/director/plans`);
  return data.plans;
}

export async function materializeDirectorPlan(
  planId: string,
): Promise<{ decision: EditDecision }> {
  return fetchJson(`/director/plans/${planId}/materialize`, { method: "POST" });
}

export async function startChatSession(body: {
  project_id: string;
  plan_id?: string;
  edl?: unknown;
}): Promise<{ session: { id: string } }> {
  return fetchJson("/chat/sessions", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function chatMessage(
  sessionId: string,
  message: string,
): Promise<{
  edl: { clips: unknown[]; global_colour: { preset: string } };
  patches: Array<{ op: string }>;
}> {
  return fetchJson(`/chat/sessions/${sessionId}/message`, {
    method: "POST",
    body: JSON.stringify({ message }),
  });
}

export async function chatUndo(
  sessionId: string,
): Promise<{ edl: { global_colour: { preset: string } } }> {
  return fetchJson(`/chat/sessions/${sessionId}/undo`, { method: "POST" });
}

export async function chatRedo(
  sessionId: string,
): Promise<{ edl: { global_colour: { preset: string } } }> {
  return fetchJson(`/chat/sessions/${sessionId}/redo`, { method: "POST" });
}

export async function listProviders(): Promise<{
  providers: Array<{
    id: string;
    label: string;
    available: boolean;
    requires_consent: boolean;
    status?: string;
  }>;
  offline_limits: string;
}> {
  return fetchJson("/providers");
}

export async function setProviderFlags(
  provider: string,
  body: { enabled: boolean; consent_external: boolean },
): Promise<unknown> {
  return fetchJson(`/providers/${provider}/flags`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

/* --- Phase 5: music / SFX / motion / transitions --- */

export async function fetchMusicStatus(): Promise<Record<string, unknown>> {
  return fetchJson("/music/status");
}

export async function listMusicTracks(
  projectId?: string | null,
): Promise<Array<Record<string, unknown>>> {
  const q = projectId ? `?project_id=${encodeURIComponent(projectId)}` : "";
  const data = await fetchJson<{ tracks: Array<Record<string, unknown>> }>(
    `/music/tracks${q}`,
  );
  return data.tracks;
}

export async function importMusicTrack(body: {
  path: string;
  licence_type: string;
  licence_notes?: string;
  owner_attested: boolean;
  title?: string;
  artist?: string;
  mood?: string;
  project_id?: string | null;
}): Promise<{ track: Record<string, unknown> }> {
  return fetchJson("/music/import", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function recommendMusic(params: {
  project_id?: string | null;
  preset_id?: string | null;
  mood?: string | null;
}): Promise<Array<Record<string, unknown>>> {
  const sp = new URLSearchParams();
  if (params.project_id) sp.set("project_id", params.project_id);
  if (params.preset_id) sp.set("preset_id", params.preset_id);
  if (params.mood) sp.set("mood", params.mood);
  const q = sp.toString() ? `?${sp}` : "";
  const data = await fetchJson<{ tracks: Array<Record<string, unknown>> }>(
    `/music/recommend${q}`,
  );
  return data.tracks;
}

export async function beatSyncCuts(body: {
  cut_times_ms: number[];
  music_track_id?: string;
  beats?: Array<{ time_ms: number; index?: number }>;
  montage?: boolean;
  transition_kind?: string;
  intensity?: string;
  max_snap_ms?: number;
}): Promise<{
  snapped_cuts: Array<{ time_ms: number; snapped: boolean }>;
  transitions: Array<Record<string, unknown>>;
}> {
  return fetchJson("/music/beat-sync", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function listSfxAssets(): Promise<{
  assets: Array<Record<string, unknown>>;
  licence_note: string;
}> {
  return fetchJson("/sfx");
}

export async function planSfx(
  projectId: string,
  body: { transition_times_ms: number[]; intensity?: string },
): Promise<{ placements: Array<Record<string, unknown>> }> {
  return fetchJson(`/projects/${projectId}/sfx/plan`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function listSfxPlacements(
  projectId: string,
): Promise<Array<Record<string, unknown>>> {
  const data = await fetchJson<{ placements: Array<Record<string, unknown>> }>(
    `/projects/${projectId}/sfx/placements`,
  );
  return data.placements;
}

export async function fetchTransitionCatalog(): Promise<{
  transitions: Array<Record<string, unknown>>;
  default_intensity: string;
  note: string;
}> {
  return fetchJson("/transitions/catalog");
}

export async function listMotionTemplates(): Promise<{
  templates: Array<Record<string, unknown>>;
  remotion: Record<string, unknown>;
}> {
  return fetchJson("/motion/templates");
}

export async function previewMotionGraphics(
  projectId: string,
  body: {
    title?: string;
    lower_third?: string;
    end_card?: string;
    style?: string;
    duration_s?: number;
  },
): Promise<{
  render: { id: string; preview_path: string };
  plan: Record<string, unknown>;
  remotion: Record<string, unknown>;
}> {
  return fetchJson(`/projects/${projectId}/motion/preview`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function listMotionRenders(
  projectId: string,
): Promise<Array<Record<string, unknown>>> {
  const data = await fetchJson<{ renders: Array<Record<string, unknown>> }>(
    `/projects/${projectId}/motion/renders`,
  );
  return data.renders;
}

/* --- Phase 6: timeline / reference / broll / tracking --- */

export async function createTimeline(
  projectId: string,
  name = "Main Timeline",
): Promise<Record<string, unknown>> {
  return fetchJson(`/projects/${projectId}/timelines`, {
    method: "POST",
    body: JSON.stringify({ name }),
  });
}

export async function listTimelines(
  projectId: string,
): Promise<Array<{ id: string; name: string; updated_at: string }>> {
  const data = await fetchJson<{
    timelines: Array<{ id: string; name: string; updated_at: string }>;
  }>(`/projects/${projectId}/timelines`);
  return data.timelines;
}

export async function getTimeline(
  timelineId: string,
): Promise<Record<string, unknown>> {
  return fetchJson(`/timelines/${timelineId}`);
}

export async function timelineOp(
  timelineId: string,
  op: string,
  payload: Record<string, unknown>,
): Promise<Record<string, unknown>> {
  return fetchJson(`/timelines/${timelineId}/op`, {
    method: "POST",
    body: JSON.stringify({ op, payload }),
  });
}

export async function timelineUndo(
  timelineId: string,
): Promise<Record<string, unknown>> {
  return fetchJson(`/timelines/${timelineId}/undo`, { method: "POST" });
}

export async function timelineRedo(
  timelineId: string,
): Promise<Record<string, unknown>> {
  return fetchJson(`/timelines/${timelineId}/redo`, { method: "POST" });
}

export async function analyzeReference(
  projectId: string,
  body: { asset_id: string; name?: string; owner_attested: boolean },
): Promise<Record<string, unknown>> {
  return fetchJson(`/projects/${projectId}/reference/analyze`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function listStyleProfiles(
  projectId: string,
): Promise<Array<Record<string, unknown>>> {
  const data = await fetchJson<{ profiles: Array<Record<string, unknown>> }>(
    `/projects/${projectId}/reference/profiles`,
  );
  return data.profiles;
}

export async function recommendBroll(
  projectId: string,
  body: {
    primary_asset_id?: string;
    keywords?: string[];
    licence_type?: string;
    attribution?: string;
  },
): Promise<Record<string, unknown>> {
  return fetchJson(`/projects/${projectId}/broll/recommend`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function listBroll(
  projectId: string,
): Promise<Array<Record<string, unknown>>> {
  const data = await fetchJson<{
    suggestions: Array<Record<string, unknown>>;
  }>(`/projects/${projectId}/broll`);
  return data.suggestions;
}

export async function trackingCapabilities(): Promise<Record<string, unknown>> {
  return fetchJson("/tracking/capabilities");
}

export async function runTracking(
  projectId: string,
  body: { asset_id: string; max_frames?: number },
): Promise<Record<string, unknown>> {
  return fetchJson(`/projects/${projectId}/tracking/run`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

/* --- Phase 7: motorsport / multicam / telemetry --- */

export async function motorsportStatus(): Promise<Record<string, unknown>> {
  return fetchJson("/motorsport/status");
}

export async function tagCameraAngle(
  projectId: string,
  body: { asset_id: string; tag: string },
): Promise<Record<string, unknown>> {
  return fetchJson(`/projects/${projectId}/motorsport/tag-camera`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function listCameraAngles(
  projectId: string,
): Promise<Array<Record<string, unknown>>> {
  const data = await fetchJson<{ angles: Array<Record<string, unknown>> }>(
    `/projects/${projectId}/motorsport/camera-angles`,
  );
  return data.angles;
}

export async function planMotorsport(
  projectId: string,
  body: {
    asset_ids: string[];
    preset_id?: string;
    name?: string;
    music_track_id?: string;
    telemetry_id?: string;
    vehicle_info?: Record<string, string>;
    race_title?: string;
    enable_slowmo?: boolean;
    speed_ramp_overrides?: Record<string, number | boolean | null>;
    enable_vehicle_tracking?: boolean;
  },
): Promise<Record<string, unknown>> {
  return fetchJson(`/projects/${projectId}/motorsport/plan`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function configureSpeedRamps(body: {
  enabled?: boolean;
  high_fps_threshold?: number;
  mid_fps_threshold?: number;
  high_fps_speed?: number;
  mid_fps_speed?: number;
  low_fps_speed?: number | null;
  max_ramps?: number;
}): Promise<Record<string, unknown>> {
  return fetchJson("/motorsport/speed-ramps/configure", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function listMotorsportSessions(
  projectId: string,
): Promise<Array<Record<string, unknown>>> {
  const data = await fetchJson<{ sessions: Array<Record<string, unknown>> }>(
    `/projects/${projectId}/motorsport/sessions`,
  );
  return data.sessions;
}

export async function syncMulticam(
  projectId: string,
  body: { asset_ids: string[]; name?: string; prefer?: string },
): Promise<Record<string, unknown>> {
  return fetchJson(`/projects/${projectId}/multicam/sync`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function listMulticamGroups(
  projectId: string,
): Promise<Array<Record<string, unknown>>> {
  const data = await fetchJson<{ groups: Array<Record<string, unknown>> }>(
    `/projects/${projectId}/multicam`,
  );
  return data.groups;
}

export async function importTelemetry(
  projectId: string,
  body: { path: string; owner_attested: boolean; notes?: string },
): Promise<Record<string, unknown>> {
  return fetchJson(`/projects/${projectId}/telemetry/import`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function listTelemetry(
  projectId: string,
): Promise<Array<Record<string, unknown>>> {
  const data = await fetchJson<{ sources: Array<Record<string, unknown>> }>(
    `/projects/${projectId}/telemetry`,
  );
  return data.sources;
}

export async function planTelemetryOverlays(
  projectId: string,
  body: {
    telemetry_id?: string;
    vehicle_info?: Record<string, string>;
    race_title?: string;
  },
): Promise<Record<string, unknown>> {
  return fetchJson(`/projects/${projectId}/telemetry/overlays`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

/* --- Phase 8: QA / publish / optimize --- */

export async function runQa(
  projectId: string,
  body: {
    media_path?: string;
    export_id?: string;
    expected_aspect?: string;
    expected_min_duration_ms?: number;
    caption_path?: string;
    auto_fix?: boolean;
  },
): Promise<Record<string, unknown>> {
  return fetchJson(`/projects/${projectId}/qa/run`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function listQaReports(
  projectId: string,
): Promise<Array<Record<string, unknown>>> {
  const data = await fetchJson<{ reports: Array<Record<string, unknown>> }>(
    `/projects/${projectId}/qa`,
  );
  return data.reports;
}

export async function preparePublish(
  projectId: string,
  body: {
    export_id?: string;
    title_hint?: string;
    platform?: string;
    include_hashtags?: boolean;
  },
): Promise<Record<string, unknown>> {
  return fetchJson(`/projects/${projectId}/publish/prepare`, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function listPublishPackages(
  projectId: string,
): Promise<Array<Record<string, unknown>>> {
  const data = await fetchJson<{ packages: Array<Record<string, unknown>> }>(
    `/projects/${projectId}/publish`,
  );
  return data.packages;
}

export interface FirstLaunchDiagnostics {
  ok: boolean;
  status: "pass" | "warn" | "fail" | string;
  summary: string;
  checks: Record<
    string,
    {
      id?: string;
      status: string;
      message?: string;
      [key: string]: unknown;
    }
  >;
  recommendations: string[];
  runtime?: Record<string, unknown>;
  hardware?: HardwareResponse;
  connectivity?: {
    online?: boolean;
    status?: string;
    message?: string;
  };
}

export async function firstLaunchDiagnostics(): Promise<FirstLaunchDiagnostics> {
  return fetchJson<FirstLaunchDiagnostics>("/diagnostics/first-launch");
}

export async function getConnectivity(): Promise<ConnectivityResponse> {
  return fetchJson<ConnectivityResponse>("/connectivity");
}

export async function optimizeDiagnostics(): Promise<Record<string, unknown>> {
  return fetchJson("/optimize/diagnostics");
}

export async function optimizeCleanup(body: {
  dry_run?: boolean;
  include_proxies?: boolean;
  include_motion_previews?: boolean;
  include_tmp?: boolean;
}): Promise<Record<string, unknown>> {
  return fetchJson("/optimize/cleanup", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

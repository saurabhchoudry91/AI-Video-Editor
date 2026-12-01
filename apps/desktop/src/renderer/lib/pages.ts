/** Canonical Phase 1 navigation: 22 product pages with real routes. */

export type PageStatus = "shell" | "not-implemented";

export interface AppPage {
  id: string;
  path: string;
  label: string;
  group: string;
  description: string;
  /** Phase 1: only Home + Hardware Status are interactive shells; rest are stubs. */
  status: PageStatus;
}

export const APP_PAGES: AppPage[] = [
  {
    id: "home",
    path: "/",
    label: "Home",
    group: "Workspace",
    description: "Studio overview, API status, and quick navigation.",
    status: "shell",
  },
  {
    id: "projects",
    path: "/projects",
    label: "Projects",
    group: "Workspace",
    description: "Browse and manage local editing projects.",
    status: "not-implemented",
  },
  {
    id: "new-project",
    path: "/projects/new",
    label: "New Project",
    group: "Workspace",
    description: "Create a project with media root and style preset.",
    status: "not-implemented",
  },
  {
    id: "import",
    path: "/import",
    label: "Import",
    group: "Media",
    description: "Import footage, stills, and audio into a project.",
    status: "not-implemented",
  },
  {
    id: "media-library",
    path: "/media",
    label: "Media Library",
    group: "Media",
    description: "Inspect assets, proxies, and metadata.",
    status: "not-implemented",
  },
  {
    id: "analysis",
    path: "/analysis",
    label: "Analysis",
    group: "Media",
    description: "Scene detect, quality checks, and clip insights.",
    status: "not-implemented",
  },
  {
    id: "transcription",
    path: "/transcription",
    label: "Transcription",
    group: "Media",
    description: "Speech-to-text and transcript editing.",
    status: "not-implemented",
  },
  {
    id: "auto-edit",
    path: "/auto-edit",
    label: "Auto Edit",
    group: "Edit",
    description: "One-click rough cut from style and instructions.",
    status: "not-implemented",
  },
  {
    id: "ai-director",
    path: "/ai-director",
    label: "AI Director",
    group: "Edit",
    description: "Natural-language directing and EDL decisions.",
    status: "not-implemented",
  },
  {
    id: "timeline",
    path: "/timeline",
    label: "Timeline",
    group: "Edit",
    description: "Multi-track timeline editor.",
    status: "not-implemented",
  },
  {
    id: "captions",
    path: "/captions",
    label: "Captions",
    group: "Polish",
    description: "Burned-in and sidecar caption styling.",
    status: "not-implemented",
  },
  {
    id: "audio",
    path: "/audio",
    label: "Audio",
    group: "Polish",
    description: "Mix, ducking, music sync, and loudness.",
    status: "not-implemented",
  },
  {
    id: "color",
    path: "/color",
    label: "Color",
    group: "Polish",
    description: "Colour correction and look presets.",
    status: "not-implemented",
  },
  {
    id: "transitions",
    path: "/transitions",
    label: "Transitions",
    group: "Polish",
    description: "Cuts, dissolves, and motion transitions.",
    status: "not-implemented",
  },
  {
    id: "motion-graphics",
    path: "/motion-graphics",
    label: "Motion Graphics",
    group: "Polish",
    description: "Titles, lower-thirds, and motion templates.",
    status: "not-implemented",
  },
  {
    id: "broll",
    path: "/broll",
    label: "B-Roll",
    group: "Advanced",
    description: "B-roll suggestions and placement.",
    status: "not-implemented",
  },
  {
    id: "multicam",
    path: "/multicam",
    label: "Multicam",
    group: "Advanced",
    description: "Sync and switch multicamera angles.",
    status: "not-implemented",
  },
  {
    id: "motorsport",
    path: "/motorsport",
    label: "Motorsport",
    group: "Advanced",
    description: "Motorsport-specific multicam and telemetry mode.",
    status: "not-implemented",
  },
  {
    id: "preview",
    path: "/preview",
    label: "Preview",
    group: "Deliver",
    description: "Program preview and playback.",
    status: "not-implemented",
  },
  {
    id: "export",
    path: "/export",
    label: "Export",
    group: "Deliver",
    description: "Render and package publish-ready MP4 outputs.",
    status: "not-implemented",
  },
  {
    id: "qa",
    path: "/qa",
    label: "QA Review",
    group: "Deliver",
    description: "Automated quality checks before publish.",
    status: "not-implemented",
  },
  {
    id: "settings",
    path: "/settings",
    label: "Settings",
    group: "System",
    description: "Preferences, privacy, and hardware status.",
    status: "shell",
  },
];

export function groupPages(pages: AppPage[] = APP_PAGES): Record<string, AppPage[]> {
  return pages.reduce<Record<string, AppPage[]>>((acc, page) => {
    (acc[page.group] ??= []).push(page);
    return acc;
  }, {});
}

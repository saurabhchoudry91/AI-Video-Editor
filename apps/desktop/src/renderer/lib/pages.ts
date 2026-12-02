/** Canonical Phase 1 navigation: 22 product pages with real routes. */

export type PageStatus = "shell" | "not-implemented";

export interface AppPage {
  id: string;
  path: string;
  label: string;
  group: string;
  description: string;
  /** shell = interactive Phase 1/2 surface; not-implemented = honest stub. */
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
    status: "shell",
  },
  {
    id: "new-project",
    path: "/projects/new",
    label: "New Project",
    group: "Workspace",
    description: "Create a project with media root and style preset.",
    status: "shell",
  },
  {
    id: "import",
    path: "/import",
    label: "Import",
    group: "Media",
    description: "Import footage, stills, and audio into a project.",
    status: "shell",
  },
  {
    id: "media-library",
    path: "/media",
    label: "Media Library",
    group: "Media",
    description: "Inspect assets, proxies, and metadata.",
    status: "shell",
  },
  {
    id: "analysis",
    path: "/analysis",
    label: "Reference",
    group: "Media",
    description: "Reference style profiles and scene analysis.",
    status: "shell",
  },
  {
    id: "transcription",
    path: "/transcription",
    label: "Transcription",
    group: "Media",
    description: "Speech-to-text and transcript editing.",
    status: "shell",
  },
  {
    id: "auto-edit",
    path: "/auto-edit",
    label: "Auto Edit",
    group: "Edit",
    description: "One-click rough cut from style and instructions.",
    status: "shell",
  },
  {
    id: "ai-director",
    path: "/ai-director",
    label: "AI Director",
    group: "Edit",
    description: "Natural-language directing and EDL decisions.",
    status: "shell",
  },
  {
    id: "timeline",
    path: "/timeline",
    label: "Timeline",
    group: "Edit",
    description: "Multi-track timeline editor.",
    status: "shell",
  },
  {
    id: "captions",
    path: "/captions",
    label: "Captions",
    group: "Polish",
    description: "Burned-in and sidecar caption styling.",
    status: "shell",
  },
  {
    id: "audio",
    path: "/audio",
    label: "Audio",
    group: "Polish",
    description: "Loudness, user-owned music library, and sparse SFX.",
    status: "shell",
  },
  {
    id: "color",
    path: "/color",
    label: "Color",
    group: "Polish",
    description: "Colour correction and look presets.",
    status: "shell",
  },
  {
    id: "transitions",
    path: "/transitions",
    label: "Transitions",
    group: "Polish",
    description: "Cuts, whip/blur/fade variants, and beat-sync.",
    status: "shell",
  },
  {
    id: "motion-graphics",
    path: "/motion-graphics",
    label: "Motion Graphics",
    group: "Polish",
    description: "Titles, lower-thirds, and motion templates.",
    status: "shell",
  },
  {
    id: "broll",
    path: "/broll",
    label: "B-Roll",
    group: "Advanced",
    description: "B-roll suggestions and placement.",
    status: "shell",
  },
  {
    id: "multicam",
    path: "/multicam",
    label: "Multicam",
    group: "Advanced",
    description: "Sync and switch multicamera angles.",
    status: "shell",
  },
  {
    id: "motorsport",
    path: "/motorsport",
    label: "Motorsport",
    group: "Advanced",
    description: "Motorsport-specific multicam and telemetry mode.",
    status: "shell",
  },
  {
    id: "preview",
    path: "/preview",
    label: "Preview",
    group: "Deliver",
    description: "Program preview and playback.",
    status: "shell",
  },
  {
    id: "export",
    path: "/export",
    label: "Export",
    group: "Deliver",
    description: "Render and package publish-ready MP4 outputs.",
    status: "shell",
  },
  {
    id: "qa",
    path: "/qa",
    label: "QA Review",
    group: "Deliver",
    description: "Automated quality checks before publish.",
    status: "shell",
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

/** True when NavLink should use `end` so nested routes do not keep the parent active. */
export function navLinkEnd(path: string, pages: AppPage[] = APP_PAGES): boolean {
  if (path === "/") return true;
  return pages.some(
    (other) => other.path !== path && other.path.startsWith(`${path}/`),
  );
}

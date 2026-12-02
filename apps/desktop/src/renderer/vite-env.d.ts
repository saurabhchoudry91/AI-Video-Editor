/// <reference types="vite/client" />

interface AvspBridge {
  platform: string;
  apiBaseUrl: string;
  version: string;
  openMediaFiles?: () => Promise<string[]>;
  getPaths?: () => Promise<{
    packaged: boolean;
    resourceRoot: string;
    apiRoot: string;
    apiPython: string;
    ffmpegDir: string | null;
    pythonRuntime: string | null;
    venvSitePackages: string | null;
  }>;
}

interface Window {
  avsp?: AvspBridge;
}

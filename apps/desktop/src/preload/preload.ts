import { contextBridge, ipcRenderer } from "electron";

contextBridge.exposeInMainWorld("avsp", {
  platform: process.platform,
  apiBaseUrl: "http://127.0.0.1:8787",
  version: "0.2.0",
  openMediaFiles: (): Promise<string[]> =>
    ipcRenderer.invoke("avsp:open-media-files"),
  getPaths: (): Promise<{
    packaged: boolean;
    resourceRoot: string;
    apiRoot: string;
    apiPython: string;
    ffmpegDir: string | null;
    pythonRuntime: string | null;
    venvSitePackages: string | null;
  }> => ipcRenderer.invoke("avsp:get-paths"),
});

export {};

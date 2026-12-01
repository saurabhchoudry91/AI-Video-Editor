import { contextBridge } from "electron";

contextBridge.exposeInMainWorld("avsp", {
  platform: process.platform,
  apiBaseUrl: "http://127.0.0.1:8787",
  version: "0.1.0",
});

export {};

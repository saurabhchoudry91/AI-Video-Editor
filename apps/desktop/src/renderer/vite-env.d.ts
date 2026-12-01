/// <reference types="vite/client" />

interface AvspBridge {
  platform: string;
  apiBaseUrl: string;
  version: string;
  openMediaFiles?: () => Promise<string[]>;
}

interface Window {
  avsp?: AvspBridge;
}

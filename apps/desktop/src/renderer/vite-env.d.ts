/// <reference types="vite/client" />

interface AvspBridge {
  platform: string;
  apiBaseUrl: string;
  version: string;
}

interface Window {
  avsp?: AvspBridge;
}

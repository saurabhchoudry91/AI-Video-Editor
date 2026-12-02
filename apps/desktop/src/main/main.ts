import { app, BrowserWindow, dialog, ipcMain, shell } from "electron";
import { ChildProcessWithoutNullStreams, spawn } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";

const API_HOST = "127.0.0.1";
const API_PORT = "8787";
const API_ORIGIN = `http://${API_HOST}:${API_PORT}`;
/** Packaged cold start imports OpenCV/MediaPipe — allow a long first boot. */
const API_READY_TIMEOUT_MS = 60_000;
const API_WATCHDOG_MS = 4_000;

let mainWindow: BrowserWindow | null = null;
let apiProcess: ChildProcessWithoutNullStreams | null = null;
let apiWatchdog: NodeJS.Timeout | null = null;
let shuttingDown = false;
let lastApiPython = "";

function isPackaged(): boolean {
  return app.isPackaged;
}

/** Dev: monorepo root. Packaged: resources/ beside the Electron binary. */
function resourceRoot(): string {
  if (isPackaged()) {
    return process.resourcesPath;
  }
  // dist-electron/main.js → apps/desktop → repo root
  return path.resolve(__dirname, "../../..");
}

function apiRoot(): string {
  if (isPackaged()) {
    return path.join(process.resourcesPath, "api");
  }
  return path.join(resourceRoot(), "apps", "api");
}

function venvPython(): string {
  const win = process.platform === "win32";
  const candidates = [
    path.join(
      apiRoot(),
      ".venv",
      win ? "Scripts" : "bin",
      win ? "python.exe" : "python",
    ),
    // Frozen / alternate layout (optional future PyInstaller drop-in)
    path.join(apiRoot(), "runtime", win ? "python.exe" : "bin/python"),
  ];
  for (const candidate of candidates) {
    if (fs.existsSync(candidate)) return candidate;
  }
  return candidates[0];
}

/** Relocatable stdlib shipped beside the venv (Windows NSIS). */
function packagedRuntimePython(): string | null {
  const win = process.platform === "win32";
  const candidate = path.join(
    apiRoot(),
    "python-runtime",
    win ? "python.exe" : "bin/python",
  );
  return fs.existsSync(candidate) ? candidate : null;
}

function venvSitePackages(): string | null {
  const win = path.join(apiRoot(), ".venv", "Lib", "site-packages");
  if (fs.existsSync(win)) return win;
  // Dev Linux/mac layout
  try {
    const lib = path.join(apiRoot(), ".venv", "lib");
    if (!fs.existsSync(lib)) return null;
    for (const name of fs.readdirSync(lib)) {
      if (name.startsWith("python")) {
        const site = path.join(lib, name, "site-packages");
        if (fs.existsSync(site)) return site;
      }
    }
  } catch {
    /* ignore */
  }
  return null;
}

function apiPython(): string {
  return packagedRuntimePython() ?? venvPython();
}

function buildApiEnv(): NodeJS.ProcessEnv {
  const env: NodeJS.ProcessEnv = {
    ...process.env,
    AVSP_API_HOST: API_HOST,
    AVSP_API_PORT: API_PORT,
    AVSP_PACKAGED: isPackaged() ? "1" : "0",
  };
  delete env.VIRTUAL_ENV;

  const ffDir = ffmpegDir();
  if (ffDir) {
    env.AVSP_FFMPEG_DIR = ffDir;
  }
  if (isPackaged()) {
    const userData = app.getPath("userData");
    env.AVSP_DATA_DIR = path.join(userData, "data");
    env.AVSP_DB_PATH = path.join(userData, "data", "studio.db");
  }

  // Prefer relocatable runtime: CI venv home paths are not valid on user PCs.
  const runtimePy = packagedRuntimePython();
  const site = venvSitePackages();
  if (runtimePy && site) {
    env.PYTHONHOME = path.dirname(runtimePy);
    env.PYTHONPATH = [apiRoot(), site].join(path.delimiter);
    env.PYTHONNOUSERSITE = "1";
  }

  return env;
}

function ffmpegDir(): string | undefined {
  const bundled = path.join(
    isPackaged() ? process.resourcesPath : path.join(resourceRoot(), "packaging"),
    "ffmpeg",
  );
  if (fs.existsSync(bundled)) return bundled;
  return undefined;
}

/** Prefer 127.0.0.1 over localhost so Chromium never tries ::1 for the Vite UI. */
function resolveDevServerUrl(): string | undefined {
  const raw = process.env.VITE_DEV_SERVER_URL;
  if (!raw) return undefined;
  return raw.replace("://localhost", "://127.0.0.1");
}

function apiHealthy(timeoutMs = 1500): Promise<boolean> {
  return new Promise((resolve) => {
    const req = http.get(`${API_ORIGIN}/health`, { timeout: timeoutMs }, (res) => {
      res.resume();
      resolve(res.statusCode === 200);
    });
    req.on("error", () => resolve(false));
    req.on("timeout", () => {
      req.destroy();
      resolve(false);
    });
  });
}

async function waitForApi(timeoutMs = API_READY_TIMEOUT_MS): Promise<boolean> {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (await apiHealthy()) return true;
    await new Promise((r) => setTimeout(r, 250));
  }
  return apiHealthy();
}

function startLocalApi(): void {
  if (apiProcess) return;

  const python = apiPython();
  const cwd = apiRoot();
  lastApiPython = python;

  if (!fs.existsSync(python)) {
    console.error(
      `[api] Python runtime missing at ${python}. ` +
        "Windows: rebuild with scripts/windows/prepare-api-bundle.ps1 so python-runtime + .venv ship in the NSIS package. " +
        "Dev: run ./scripts/bootstrap.sh.",
    );
    return;
  }

  const env = buildApiEnv();
  console.log(
    `[api] spawning ${python} at ${cwd} → ${API_ORIGIN}` +
      (env.PYTHONHOME ? ` (PYTHONHOME=${env.PYTHONHOME})` : ""),
  );
  apiProcess = spawn(
    python,
    ["-m", "uvicorn", "app.main:app", "--host", API_HOST, "--port", API_PORT],
    {
      cwd,
      env,
      stdio: "pipe",
      shell: false,
      windowsHide: true,
    },
  );

  apiProcess.stdout.on("data", (buf: Buffer) => {
    console.log(`[api] ${buf.toString().trimEnd()}`);
  });
  apiProcess.stderr.on("data", (buf: Buffer) => {
    console.error(`[api] ${buf.toString().trimEnd()}`);
  });
  apiProcess.on("exit", (code, signal) => {
    console.log(`[api] exited code=${code} signal=${signal}`);
    apiProcess = null;
  });
}

function showApiFailureDialog(): void {
  const runtime = packagedRuntimePython();
  const site = venvSitePackages();
  const lines = [
    `Could not reach the local API at ${API_ORIGIN}.`,
    "",
    `Python probed: ${lastApiPython || apiPython()}`,
    `python-runtime present: ${runtime ? "yes" : "NO"}`,
    `venv site-packages present: ${site ? "yes" : "NO"}`,
    "",
    "Recovery:",
    "1. Quit the app and relaunch (first start can take a minute).",
    "2. Free TCP port 8787 if another program holds it.",
    "3. Reinstall from the latest GitHub Actions artifact windows-nsis-installer on main.",
    "4. Dev machines: run scripts\\dev-api.ps1 (or ./scripts/dev-api.sh) then retry.",
    "",
    "After the API is up, open Settings → First-launch diagnostics.",
  ];
  dialog.showErrorBox("AI Video Studio Pro — API failed to start", lines.join("\n"));
}

async function ensureLocalApi(): Promise<boolean> {
  if (await apiHealthy()) {
    console.log(`[api] already healthy at ${API_ORIGIN}`);
    return true;
  }
  startLocalApi();
  const ready = await waitForApi();
  if (!ready) {
    console.error(
      `[api] not reachable at ${API_ORIGIN} after ${API_READY_TIMEOUT_MS}ms. ` +
        "New Project / imports will show Failed to fetch until the API is up.",
    );
    if (isPackaged()) {
      showApiFailureDialog();
    }
  }
  return ready;
}

function killApiProcessOnly(): void {
  if (!apiProcess) return;
  const child = apiProcess;
  apiProcess = null;
  if (process.platform === "win32") {
    spawn("taskkill", ["/pid", String(child.pid), "/f", "/t"], {
      shell: false,
      windowsHide: true,
    });
  } else {
    child.kill("SIGTERM");
  }
}

function startApiWatchdog(): void {
  if (apiWatchdog) return;
  apiWatchdog = setInterval(() => {
    void (async () => {
      if (shuttingDown) return;
      if (await apiHealthy()) return;
      console.warn("[api] watchdog: health check failed — attempting restart");
      // Child may be wedged (alive but not serving /health) — force respawn.
      if (apiProcess) {
        killApiProcessOnly();
        await new Promise((r) => setTimeout(r, 400));
      }
      startLocalApi();
    })();
  }, API_WATCHDOG_MS);
  // Do not keep the event loop alive solely for the watchdog after quit.
  apiWatchdog.unref?.();
}

function stopApiWatchdog(): void {
  if (!apiWatchdog) return;
  clearInterval(apiWatchdog);
  apiWatchdog = null;
}

function stopLocalApi(): void {
  stopApiWatchdog();
  if (!apiProcess) return;
  const child = apiProcess;
  apiProcess = null;
  if (process.platform === "win32") {
    spawn("taskkill", ["/pid", String(child.pid), "/f", "/t"], {
      shell: false,
      windowsHide: true,
    });
  } else {
    child.kill("SIGTERM");
  }
}

function registerIpc(): void {
  ipcMain.handle("avsp:open-media-files", async () => {
    const win = BrowserWindow.getFocusedWindow() ?? mainWindow;
    const options = {
      title: "Import media",
      properties: ["openFile", "multiSelections"] as Array<
        "openFile" | "multiSelections"
      >,
      filters: [
        {
          name: "Media",
          extensions: [
            "mp4",
            "mov",
            "mkv",
            "avi",
            "mts",
            "m2ts",
            "webm",
            "hevc",
            "h265",
            "mp3",
            "wav",
            "aac",
            "flac",
            "m4a",
            "ogg",
            "jpg",
            "jpeg",
            "png",
            "webp",
            "bmp",
            "tif",
            "tiff",
          ],
        },
        { name: "All files", extensions: ["*"] },
      ],
    };
    const result = win
      ? await dialog.showOpenDialog(win, options)
      : await dialog.showOpenDialog(options);
    return result.canceled ? [] : result.filePaths;
  });

  ipcMain.handle("avsp:get-paths", () => ({
    packaged: isPackaged(),
    resourceRoot: resourceRoot(),
    apiRoot: apiRoot(),
    apiPython: apiPython(),
    ffmpegDir: ffmpegDir() ?? null,
    apiBaseUrl: API_ORIGIN,
    pythonRuntime: packagedRuntimePython(),
    venvSitePackages: venvSitePackages(),
  }));
}

async function createWindow(): Promise<void> {
  mainWindow = new BrowserWindow({
    width: 1440,
    height: 900,
    minWidth: 1100,
    minHeight: 700,
    backgroundColor: "#0e1116",
    title: "AI Video Studio Pro",
    show: false,
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });

  mainWindow.once("ready-to-show", () => {
    mainWindow?.show();
  });

  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    void shell.openExternal(url);
    return { action: "deny" };
  });

  const devUrl = resolveDevServerUrl();
  if (devUrl) {
    await mainWindow.loadURL(devUrl);
  } else {
    await mainWindow.loadFile(path.join(__dirname, "../dist/index.html"));
  }

  mainWindow.on("closed", () => {
    mainWindow = null;
  });
}

app.whenReady().then(async () => {
  registerIpc();
  await ensureLocalApi();
  startApiWatchdog();
  await createWindow();

  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      void createWindow();
    }
  });
});

app.on("window-all-closed", () => {
  shuttingDown = true;
  stopLocalApi();
  if (process.platform !== "darwin") {
    app.quit();
  }
});

app.on("before-quit", () => {
  shuttingDown = true;
  stopLocalApi();
});

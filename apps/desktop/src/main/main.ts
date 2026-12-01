import { app, BrowserWindow, dialog, ipcMain, shell } from "electron";
import { ChildProcessWithoutNullStreams, spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const API_HOST = "127.0.0.1";
const API_PORT = "8787";

let mainWindow: BrowserWindow | null = null;
let apiProcess: ChildProcessWithoutNullStreams | null = null;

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

function apiPython(): string {
  const win = process.platform === "win32";
  const candidates = [
    path.join(
      apiRoot(),
      ".venv",
      win ? "Scripts" : "bin",
      win ? "python.exe" : "python",
    ),
    // Frozen / alternate layout (optional future PyInstaller drop-in)
    path.join(apiRoot(), win ? "runtime" : "runtime", win ? "python.exe" : "bin/python"),
  ];
  for (const candidate of candidates) {
    if (fs.existsSync(candidate)) return candidate;
  }
  return candidates[0];
}

function ffmpegDir(): string | undefined {
  const bundled = path.join(
    isPackaged() ? process.resourcesPath : path.join(resourceRoot(), "packaging"),
    "ffmpeg",
  );
  if (fs.existsSync(bundled)) return bundled;
  return undefined;
}

function startLocalApi(): void {
  if (apiProcess) return;

  const python = apiPython();
  const cwd = apiRoot();
  const ffDir = ffmpegDir();

  if (!fs.existsSync(python)) {
    console.error(
      `[api] Python runtime missing at ${python}. ` +
        "Run bootstrap / package-windows so the API venv is present.",
    );
  }

  const env: NodeJS.ProcessEnv = {
    ...process.env,
    AVSP_API_HOST: API_HOST,
    AVSP_API_PORT: API_PORT,
    AVSP_PACKAGED: isPackaged() ? "1" : "0",
  };
  if (ffDir) {
    env.AVSP_FFMPEG_DIR = ffDir;
  }
  if (isPackaged()) {
    // Prefer a user-writable data dir next to the exe / under AppData later.
    const userData = app.getPath("userData");
    env.AVSP_DATA_DIR = path.join(userData, "data");
    env.AVSP_DB_PATH = path.join(userData, "data", "studio.db");
  }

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

function stopLocalApi(): void {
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

  if (process.env.VITE_DEV_SERVER_URL) {
    await mainWindow.loadURL(process.env.VITE_DEV_SERVER_URL);
  } else {
    await mainWindow.loadFile(path.join(__dirname, "../dist/index.html"));
  }

  mainWindow.on("closed", () => {
    mainWindow = null;
  });
}

app.whenReady().then(async () => {
  registerIpc();
  startLocalApi();
  await createWindow();

  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      void createWindow();
    }
  });
});

app.on("window-all-closed", () => {
  stopLocalApi();
  if (process.platform !== "darwin") {
    app.quit();
  }
});

app.on("before-quit", () => {
  stopLocalApi();
});

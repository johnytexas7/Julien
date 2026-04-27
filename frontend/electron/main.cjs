const { app, BrowserWindow, dialog } = require("electron");
const { spawn } = require("node:child_process");
const path = require("node:path");

const FRONTEND_PORT = Number(process.env.JULIEN_IA_FRONTEND_PORT || 5173);
const BACKEND_PORT = Number(process.env.JULIEN_IA_BACKEND_PORT || 8000);
const FRONTEND_URL = `http://127.0.0.1:${FRONTEND_PORT}`;
const BACKEND_URL = `http://127.0.0.1:${BACKEND_PORT}/api/health`;

const frontendDir = path.resolve(__dirname, "..");
const repoRoot = path.resolve(frontendDir, "..");
const children = [];

function spawnProcess(command, args, options) {
  const child = spawn(command, args, {
    ...options,
    shell: true,
    windowsHide: true,
    stdio: "pipe",
  });
  child.stdout.on("data", (data) => process.stdout.write(data));
  child.stderr.on("data", (data) => process.stderr.write(data));
  children.push(child);
  return child;
}

async function isAvailable(url) {
  try {
    const response = await fetch(url, { cache: "no-store" });
    return response.ok;
  } catch {
    return false;
  }
}

async function waitFor(url, label, timeoutMs = 30000) {
  const startedAt = Date.now();
  while (Date.now() - startedAt < timeoutMs) {
    if (await isAvailable(url)) return;
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  throw new Error(`${label} ne repond pas sur ${url}`);
}

async function startLocalProcesses() {
  if (!(await isAvailable(BACKEND_URL))) {
    spawnProcess("uv", ["run", "--extra", "api", "julien-ia-api"], {
      cwd: repoRoot,
      env: { ...process.env, JULIEN_IA_BACKEND_PORT: String(BACKEND_PORT) },
    });
  }

  if (!(await isAvailable(FRONTEND_URL))) {
    spawnProcess("npm", ["run", "dev", "--", "--host", "127.0.0.1", "--port", String(FRONTEND_PORT)], {
      cwd: frontendDir,
      env: { ...process.env, VITE_API_BASE_URL: `http://127.0.0.1:${BACKEND_PORT}` },
    });
  }
}

function stopLocalProcesses() {
  for (const child of children) {
    if (!child.killed) child.kill();
  }
}

async function createWindow() {
  await startLocalProcesses();
  await waitFor(BACKEND_URL, "Le backend Julien.IA");
  await waitFor(FRONTEND_URL, "L'interface Julien.IA");

  const window = new BrowserWindow({
    width: 1320,
    height: 900,
    minWidth: 1100,
    minHeight: 720,
    backgroundColor: "#0b0f14",
    title: "Julien.IA",
    webPreferences: {
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  await window.loadURL(FRONTEND_URL);
}

app.whenReady().then(() => {
  createWindow().catch((error) => {
    dialog.showErrorBox("Julien.IA n'a pas pu demarrer", error.message);
    app.quit();
  });
});

app.on("window-all-closed", () => {
  stopLocalProcesses();
  app.quit();
});

app.on("before-quit", stopLocalProcesses);

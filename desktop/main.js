/**
 * MemoryGraph Desktop — Electron Main Process
 *
 * Spawns a lightweight Python HTTP server (desktop/server.py) and
 * loads the MemoryGraph viewer inside a native Electron window.
 */

const { app, BrowserWindow, Menu, dialog, ipcMain, shell } = require('electron');
const fs = require('fs');
const path = require('path');
const { spawn } = require('child_process');
const net = require('net');

// ─── Configuration ──────────────────────────────────────────────
const DEFAULT_PORT = 9876;
const PROJECT_ROOT = path.resolve(__dirname, '..');
const SERVER_SCRIPT = path.join(__dirname, 'server.py');
const PYTHON = process.platform === 'win32' ? 'python' : 'python3';

let mainWindow = null;
let serverProcess = null;
let serverPort = DEFAULT_PORT;

// ─── Port Finder ────────────────────────────────────────────────
function findFreePort(startPort) {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.listen(startPort, '127.0.0.1', () => {
      const { port } = server.address();
      server.close(() => resolve(port));
    });
    server.on('error', () => {
      resolve(findFreePort(startPort + 1));
    });
  });
}

// ─── Python Server Lifecycle ────────────────────────────────────
async function startPythonServer(outputDir) {
  serverPort = await findFreePort(DEFAULT_PORT);

  const args = [
    SERVER_SCRIPT,
    '--port', String(serverPort),
    '--output-dir', outputDir,
    '--project-root', PROJECT_ROOT,
  ];

  console.log(`[MemoryGraph] Starting Python server: ${PYTHON} ${args.join(' ')}`);

  serverProcess = spawn(PYTHON, args, {
    cwd: PROJECT_ROOT,
    stdio: ['pipe', 'pipe', 'pipe'],
    env: { ...process.env, PYTHONUNBUFFERED: '1' },
  });

  serverProcess.stdout.on('data', (data) => {
    const msg = data.toString().trim();
    console.log(`[server] ${msg}`);
    // When server prints it's ready, load the UI
    if (msg.includes('serving') || msg.includes('Started')) {
      loadApp();
    }
  });

  serverProcess.stderr.on('data', (data) => {
    console.error(`[server:err] ${data.toString().trim()}`);
  });

  serverProcess.on('close', (code) => {
    console.log(`[MemoryGraph] Python server exited with code ${code}`);
    serverProcess = null;
  });

  // Give the server a moment to start, then load regardless
  setTimeout(() => loadApp(), 2500);
}

function stopPythonServer() {
  if (serverProcess) {
    console.log('[MemoryGraph] Stopping Python server...');
    serverProcess.kill('SIGTERM');
    serverProcess = null;
  }
}

// ─── Window & App ───────────────────────────────────────────────
function createWindow() {
  const iconPath = path.join(__dirname, 'icon.png');
  mainWindow = new BrowserWindow({
    width: 1440,
    height: 900,
    minWidth: 900,
    minHeight: 600,
    title: 'MemoryGraph',
    ...(fs.existsSync(iconPath) ? { icon: iconPath } : {}),
    backgroundColor: '#070b14',
    titleBarStyle: 'hiddenInset',
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  // Show a loading screen while Python boots
  mainWindow.loadURL(`data:text/html;charset=utf-8,${encodeURIComponent(loadingHTML())}`);

  mainWindow.on('closed', () => {
    mainWindow = null;
  });
}

function loadApp() {
  if (!mainWindow) return;
  const url = `http://127.0.0.1:${serverPort}/`;
  console.log(`[MemoryGraph] Loading UI from ${url}`);
  mainWindow.loadURL(url);
}

function loadingHTML() {
  return `<!doctype html>
<html><head><style>
  body {
    margin: 0; height: 100vh;
    display: grid; place-items: center;
    background: radial-gradient(circle at 15% 10%, #172554, transparent 40%),
                radial-gradient(circle at 85% 90%, #2e1065, transparent 40%),
                #070b14;
    color: #f8fafc; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  }
  .loader {
    text-align: center;
  }
  .orb {
    width: 64px; height: 64px; margin: 0 auto 24px;
    border-radius: 16px;
    background: linear-gradient(135deg, #38bdf8, #a78bfa);
    animation: pulse 1.5s ease-in-out infinite;
    display: grid; place-items: center; font-size: 32px;
    box-shadow: 0 0 40px rgba(56, 189, 248, 0.4);
  }
  @keyframes pulse {
    0%, 100% { transform: scale(1); opacity: 1; }
    50% { transform: scale(1.08); opacity: 0.85; }
  }
  h2 { font-size: 22px; font-weight: 800; letter-spacing: -0.03em; margin-bottom: 8px; }
  p { color: #94a3b8; font-size: 13px; }
</style></head><body>
  <div class="loader">
    <div class="orb">🪐</div>
    <h2>MemoryGraph</h2>
    <p>Starting local engine...</p>
  </div>
</body></html>`;
}

// ─── Application Menu ───────────────────────────────────────────
function buildMenu() {
  const template = [
    {
      label: 'MemoryGraph',
      submenu: [
        {
          label: 'Open Media Folder...',
          accelerator: 'CmdOrCtrl+O',
          click: async () => {
            const result = await dialog.showOpenDialog(mainWindow, {
              properties: ['openDirectory'],
              title: 'Select your media folder',
            });
            if (!result.canceled && result.filePaths.length > 0) {
              const folder = result.filePaths[0];
              mainWindow.webContents.send('scan-folder', folder);
              // Trigger a scan via the API
              try {
                const http = require('http');
                const body = JSON.stringify({ source: folder });
                const req = http.request({
                  hostname: '127.0.0.1', port: serverPort,
                  path: '/api/scan', method: 'POST',
                  headers: { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(body) },
                }, (res) => {
                  console.log(`[MemoryGraph] Scan triggered: ${res.statusCode}`);
                });
                req.write(body);
                req.end();
              } catch (err) {
                console.error('[MemoryGraph] Scan trigger error:', err);
              }
            }
          },
        },
        { type: 'separator' },
        {
          label: 'Server Status',
          click: () => {
            shell.openExternal(`http://127.0.0.1:${serverPort}/api/status`);
          },
        },
        { type: 'separator' },
        { role: 'quit' },
      ],
    },
    {
      label: 'View',
      submenu: [
        { role: 'reload' },
        { role: 'forceReload' },
        { role: 'toggleDevTools' },
        { type: 'separator' },
        { role: 'resetZoom' },
        { role: 'zoomIn' },
        { role: 'zoomOut' },
        { type: 'separator' },
        { role: 'togglefullscreen' },
      ],
    },
    {
      label: 'Help',
      submenu: [
        {
          label: 'Documentation',
          click: () => { shell.openExternal('https://github.com/MemoryGraph/memorygraph'); },
        },
        {
          label: 'About',
          click: () => {
            dialog.showMessageBox(mainWindow, {
              type: 'info',
              title: 'About MemoryGraph',
              message: 'MemoryGraph v0.1.0',
              detail: 'Local-first visual knowledge & media organizer.\n100% offline. Your memories stay on your machine.',
            });
          },
        },
      ],
    },
  ];

  Menu.setApplicationMenu(Menu.buildFromTemplate(template));
}

// ─── IPC Handlers ───────────────────────────────────────────────
ipcMain.handle('get-server-url', () => `http://127.0.0.1:${serverPort}`);
ipcMain.handle('get-project-root', () => PROJECT_ROOT);

ipcMain.handle('open-folder-dialog', async () => {
  const result = await dialog.showOpenDialog(mainWindow, {
    properties: ['openDirectory'],
    title: 'Select media folder',
  });
  return result.canceled ? null : result.filePaths[0];
});

ipcMain.handle('open-save-dialog', async (_, defaultPath) => {
  const result = await dialog.showSaveDialog(mainWindow, {
    title: 'Export Collection To...',
    defaultPath: defaultPath || 'MemoryGraph_Export',
    properties: ['createDirectory'],
  });
  return result.canceled ? null : result.filePath;
});

// ─── App Lifecycle ──────────────────────────────────────────────
app.whenReady().then(async () => {
  // Prefer ./output, falling back to ./sample_output if it already has an index
  const defaultOutput = path.join(PROJECT_ROOT, 'output');
  const sampleOutput = path.join(PROJECT_ROOT, 'sample_output');
  const outputDir =
    !fs.existsSync(path.join(defaultOutput, 'index.json')) &&
    fs.existsSync(path.join(sampleOutput, 'index.json'))
      ? sampleOutput
      : defaultOutput;

  createWindow();
  buildMenu();
  await startPythonServer(outputDir);

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow();
      loadApp();
    }
  });
});

app.on('window-all-closed', () => {
  stopPythonServer();
  if (process.platform !== 'darwin') app.quit();
});

app.on('before-quit', () => {
  stopPythonServer();
});

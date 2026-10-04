/**
 * MemoryGraph Desktop — Preload Script
 *
 * Exposes a safe `memoryGraph` API to the renderer process
 * via contextBridge. The UI can call these methods to interact
 * with the Electron main process and the local Python server.
 */

const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('memoryGraph', {
  /**
   * Get the URL of the running Python backend server.
   * @returns {Promise<string>} e.g. "http://127.0.0.1:9876"
   */
  getServerUrl: () => ipcRenderer.invoke('get-server-url'),

  /**
   * Get the project root directory path.
   * @returns {Promise<string>}
   */
  getProjectRoot: () => ipcRenderer.invoke('get-project-root'),

  /**
   * Open a native folder picker dialog.
   * @returns {Promise<string|null>} The selected folder path, or null if cancelled.
   */
  openFolderDialog: () => ipcRenderer.invoke('open-folder-dialog'),

  /**
   * Open a native save dialog for export destination.
   * @param {string} defaultPath - Default file/folder name.
   * @returns {Promise<string|null>} The selected path, or null if cancelled.
   */
  openSaveDialog: (defaultPath) => ipcRenderer.invoke('open-save-dialog', defaultPath),

  /**
   * Listen for scan-folder events from the main process menu.
   * @param {function} callback - Called with the folder path string.
   */
  onScanFolder: (callback) => {
    ipcRenderer.on('scan-folder', (_event, folderPath) => {
      callback(folderPath);
    });
  },

  /**
   * Platform information.
   */
  platform: process.platform,
  isElectron: true,
});

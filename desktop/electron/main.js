'use strict';

const path = require('path');
const { pathToFileURL } = require('url');
const { app, BrowserWindow, Menu, dialog, shell, ipcMain } = require('electron');
const { startLocalBackend } = require('./lib/backend');
const { readAuthBase, postLogin } = require('./lib/auth-login');
const { readFeedUrl } = require('./lib/update-config');
const { createBatchManager } = require('./lib/batch-cut');

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
}

let mainWindow = null;
let backend = null;
let stopping = false;
let quitForUpdate = false;
let batchManager = null;
let quitDialogOpen = false;
let batchIpcReady = false;

function loadingFileUrl() {
  return pathToFileURL(path.join(__dirname, 'resources', 'loading.html')).href;
}

function isAllowedLocalHttp(url) {
  return /^https?:\/\/(127\.0\.0\.1|localhost)(:\d+)?(\/|$)/i.test(url);
}

function isAllowedLoadingFile(url) {
  try {
    return url === loadingFileUrl();
  } catch {
    return false;
  }
}

function assertBatchIpcSender(event) {
  const webContents = event && event.sender;
  if (!webContents || !mainWindow || mainWindow.isDestroyed()) {
    throw new Error('拒绝：无效的批量裁片调用方');
  }
  if (webContents.id !== mainWindow.webContents.id) {
    throw new Error('拒绝：批量裁片 IPC 仅允许主窗口');
  }
  const url = webContents.getURL() || '';
  if (!isAllowedLocalHttp(url) && !isAllowedLoadingFile(url)) {
    throw new Error('拒绝：批量裁片 IPC 来源不是本机页面');
  }
}

function createWindow() {
  // 图1：去掉 File/Edit/View/Window/Help 默认菜单
  Menu.setApplicationMenu(null);

  mainWindow = new BrowserWindow({
    width: 1440,
    height: 900,
    show: false,
    autoHideMenuBar: true,
    icon: path.join(__dirname, 'resources', 'icon.png'),
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      webSecurity: true,
    },
  });

  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    if (isAllowedLocalHttp(url)) return { action: 'allow' };
    shell.openExternal(url);
    return { action: 'deny' };
  });

  mainWindow.webContents.on('will-navigate', (event, url) => {
    if (isAllowedLocalHttp(url) || isAllowedLoadingFile(url)) return;
    event.preventDefault();
  });

  mainWindow.on('closed', () => {
    mainWindow = null;
  });

  // 图2：启动页不展示文案；仅作失败时的暗色底
  mainWindow.loadURL(loadingFileUrl());
}

function showWindow() {
  if (mainWindow && !mainWindow.isDestroyed() && !mainWindow.isVisible()) {
    mainWindow.show();
  }
}

function updateConfigPath() {
  if (app.isPackaged) return path.join(process.resourcesPath, 'update-config.json');
  return path.join(__dirname, 'resources', 'update-config.json');
}

function setupUpdates() {
  let feedUrl = '';
  try {
    feedUrl = readFeedUrl(updateConfigPath());
  } catch (error) {
    console.error(error);
    return;
  }
  if (!app.isPackaged || !feedUrl) return;

  const { autoUpdater } = require('electron-updater');
  autoUpdater.autoDownload = false;
  autoUpdater.autoInstallOnAppQuit = false;
  autoUpdater.setFeedURL({ provider: 'generic', url: feedUrl });

  autoUpdater.on('error', (error) => {
    console.error(error);
  });

  const ask = (options) => {
    const parent = mainWindow && !mainWindow.isDestroyed() ? mainWindow : null;
    return parent ? dialog.showMessageBox(parent, options) : dialog.showMessageBox(options);
  };

  autoUpdater.on('update-available', (info) => {
    const version = info && info.version ? info.version : '';
    ask({
      type: 'info',
      buttons: ['下载并安装', '稍后'],
      defaultId: 0,
      cancelId: 1,
      noLink: true,
      title: '发现新版本',
      message: version ? `发现新版本 ${version}` : '发现新版本',
      detail: '下载完成后会提示重启并安装。',
    }).then(({ response }) => {
      if (response === 0) autoUpdater.downloadUpdate().catch((error) => console.error(error));
    }).catch((error) => console.error(error));
  });

  autoUpdater.on('update-downloaded', () => {
    ask({
      type: 'info',
      buttons: ['立即重启安装', '稍后'],
      defaultId: 0,
      cancelId: 1,
      noLink: true,
      title: '更新已下载',
      message: '更新已下载，重启后完成安装。',
    }).then(({ response }) => {
      if (response !== 0) return;
      quitForUpdate = true;
      const done = backend ? stopBackend() : Promise.resolve();
      done.finally(() => {
        backend = null;
        autoUpdater.quitAndInstall(false, true);
      });
    }).catch((error) => console.error(error));
  });

  autoUpdater.checkForUpdates().catch((error) => console.error(error));
}

function authConfigPath() {
  return path.join(__dirname, 'resources', 'auth-config.json');
}

function currentAuthBase() {
  try {
    return readAuthBase(authConfigPath());
  } catch {
    return 'http://8.148.10.32';
  }
}

function setupBatchIpc() {
  if (!batchManager) {
    batchManager = createBatchManager({ getMainWindow: () => mainWindow });
  }
  if (batchIpcReady) return;
  batchIpcReady = true;
  ipcMain.handle('batch:pickDirectory', async (event) => {
    assertBatchIpcSender(event);
    return batchManager.pickDirectory(mainWindow);
  });
  ipcMain.handle('batch:start', async (event, payload) => {
    assertBatchIpcSender(event);
    return batchManager.startBatch(payload || {});
  });
  ipcMain.handle('batch:getStatus', async (event) => {
    assertBatchIpcSender(event);
    return batchManager.getStatus();
  });
}

ipcMain.handle('auth:login', (_event, body) => postLogin(currentAuthBase(), body));

async function boot() {
  createWindow();
  setupBatchIpc();
  try {
    backend = await startLocalBackend({ env: { GARMENT_AUTH_BASE_URL: currentAuthBase() } });
    if (!mainWindow) return;
    await mainWindow.loadURL(new URL('app/login.html', backend.baseUrl).href);
    showWindow();
    setupUpdates();
  } catch (error) {
    const message = error && error.message ? error.message : String(error);
    const hint = `${message}\n\n正式桌面包应使用内置后端（无需安装 Python）。若为开发态源码启动，才需要本机 Python 3。`;
    showWindow();
    if (mainWindow && !mainWindow.isDestroyed()) {
      await mainWindow.webContents.executeJavaScript(
        `window.__showDesktopError(${JSON.stringify(hint)})`,
        true,
      ).catch(() => {});
    }
    console.error(hint);
  }
}

async function stopBackend() {
  if (stopping) return;
  stopping = true;
  if (batchManager) {
    try {
      await batchManager.requestStopAll();
    } catch (error) {
      console.error(error);
    }
  }
  if (backend) {
    try {
      await backend.stop();
    } catch (error) {
      console.error(error);
    }
    backend = null;
  }
}

async function confirmQuitIfBatchRunning() {
  if (!batchManager || !batchManager.hasUnfinished()) return true;
  if (quitDialogOpen) return false;
  quitDialogOpen = true;
  try {
    const parent = mainWindow && !mainWindow.isDestroyed() ? mainWindow : null;
    const options = {
      type: 'warning',
      buttons: ['退出并停止批量', '继续处理'],
      defaultId: 1,
      cancelId: 1,
      noLink: true,
      title: '批量裁片未结束',
      message: '仍有批量裁片任务未完成。',
      detail: '退出将停止未完成任务并回收子进程；已保存到「工具制作」的结果会保留。',
    };
    const { response } = parent
      ? await dialog.showMessageBox(parent, options)
      : await dialog.showMessageBox(options);
    return response === 0;
  } finally {
    quitDialogOpen = false;
  }
}

if (gotLock) {
  // Windows 任务栏分组/图标：与 appId 对齐，避免落到默认 Electron 图标
  if (process.platform === 'win32') {
    app.setAppUserModelId('com.jomall.garment-workbench.desktop');
  }

  app.on('second-instance', () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore();
      mainWindow.focus();
    }
  });

  app.whenReady().then(boot);

  app.on('before-quit', (event) => {
    if (quitForUpdate) return;
    if (stopping) return;
    event.preventDefault();
    confirmQuitIfBatchRunning()
      .then((ok) => {
        if (!ok) return;
        return stopBackend().finally(() => app.exit(0));
      })
      .catch((error) => {
        console.error(error);
        stopBackend().finally(() => app.exit(0));
      });
  });

  app.on('window-all-closed', () => {
    // Quit goes through before-quit so unfinished batch gets one confirm dialog.
    if (process.platform !== 'darwin') app.quit();
  });

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) boot();
  });
}

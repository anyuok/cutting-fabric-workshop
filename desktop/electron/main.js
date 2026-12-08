'use strict';

const path = require('path');
const { pathToFileURL } = require('url');
const { app, BrowserWindow, Menu, dialog, shell, ipcMain } = require('electron');
const { startLocalBackend } = require('./lib/backend');
const { readAuthBase, postLogin } = require('./lib/auth-login');
const { readFeedUrl } = require('./lib/update-config');

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
}

let mainWindow = null;
let backend = null;
let stopping = false;
let quitForUpdate = false;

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

ipcMain.handle('auth:login', (_event, body) => postLogin(currentAuthBase(), body));

async function boot() {
  createWindow();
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
  if (backend) {
    try {
      await backend.stop();
    } catch (error) {
      console.error(error);
    }
    backend = null;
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
    if (backend) {
      event.preventDefault();
      stopBackend().finally(() => app.exit(0));
    }
  });

  app.on('window-all-closed', () => {
    stopBackend().finally(() => {
      if (process.platform !== 'darwin') app.quit();
    });
  });

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) boot();
  });
}

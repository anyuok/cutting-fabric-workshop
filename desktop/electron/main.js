'use strict';

const path = require('path');
const { execFileSync } = require('child_process');
const { pathToFileURL } = require('url');
const { app, BrowserWindow, Menu, dialog, shell, ipcMain, safeStorage } = require('electron');
const { savedLogins } = require('./lib/saved-logins');
const { startLocalBackend } = require('./lib/backend');
const {
  readAuthBase,
  postLogin,
  deleteSession,
  postVerify,
  postRefresh,
  fetchLatestVersion,
  isNewerVersion,
  toBeijingIso,
  refreshDelayMs,
  newIdempotencyKey,
} = require('./lib/auth-login');
const { createBatchManager } = require('./lib/batch-cut');

const MAX_TIMER_MS = 2147483647;
const UPDATE_RECHECK_MS = 24 * 60 * 60 * 1000;
const APP_BRAND_NAME = (() => {
  try {
    const pkg = require('./package.json');
    const name = pkg && pkg.build && pkg.build.productName;
    return String(name || pkg.description || 'JOMALL 裁片工坊').trim() || 'JOMALL 裁片工坊';
  } catch {
    return 'JOMALL 裁片工坊';
  }
})();

// Unify process/app display name (Task Manager still follows exe FileDescription on packaged builds).
app.setName(APP_BRAND_NAME);

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
}

let mainWindow = null;
let backend = null;
let stopping = false;
let quitForUpdate = false;
let batchManager = null;
let batchIpcReady = false;
let clientAccessToken = '';
let clientRefreshToken = '';
let updateCheckInFlight = false;
let updateLoginChecked = false;
let updateDayChecked = false;
let updateDayTimer = null;
let updateIpcReady = false;
let clientExpiresAt = '';
let clientSessionExpiresAt = '';
let refreshTimer = null;
let refreshInFlight = null;
let loginAtMs = 0;
let sessionIdentity = null;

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

function wantDevTools() {
  // 仅开发态（npm start / 未打包）可开控制台；正式安装包一律禁止。
  // GARMENT_OPEN_DEVTOOLS=0 可在开发态关闭自动打开与快捷键。
  if (app.isPackaged) return false;
  if (process.env.GARMENT_OPEN_DEVTOOLS === '0') return false;
  return true;
}

function toggleDevTools() {
  if (!wantDevTools()) return;
  if (!mainWindow || mainWindow.isDestroyed()) return;
  const wc = mainWindow.webContents;
  if (wc.isDevToolsOpened()) wc.closeDevTools();
  else wc.openDevTools({ mode: 'detach' });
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

  // 仅开发态：F12 / Ctrl+Shift+I 开关控制台；正式包不注册此能力。
  if (wantDevTools()) {
    mainWindow.webContents.on('before-input-event', (event, input) => {
      if (input.type !== 'keyDown') return;
      const key = String(input.key || '').toLowerCase();
      const openCombo = (input.control || input.meta) && input.shift && key === 'i';
      if (key === 'f12' || openCombo) {
        event.preventDefault();
        toggleDevTools();
      }
    });
  }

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
  if (wantDevTools() && mainWindow && !mainWindow.isDestroyed() && !mainWindow.webContents.isDevToolsOpened()) {
    mainWindow.webContents.openDevTools({ mode: 'detach' });
  }
}

function askUser(options) {
  const parent = mainWindow && !mainWindow.isDestroyed() ? mainWindow : null;
  return parent ? dialog.showMessageBox(parent, options) : dialog.showMessageBox(options);
}

function clearUpdateDayTimer() {
  if (updateDayTimer != null) {
    clearTimeout(updateDayTimer);
    updateDayTimer = null;
  }
}

function scheduleUpdateDayCheck() {
  clearUpdateDayTimer();
  if (!loginAtMs) return;
  const delay = Math.max(0, loginAtMs + UPDATE_RECHECK_MS - Date.now());
  const wait = delay > MAX_TIMER_MS ? MAX_TIMER_MS : delay;
  updateDayTimer = setTimeout(() => {
    updateDayTimer = null;
    if (delay > MAX_TIMER_MS) {
      scheduleUpdateDayCheck();
      return;
    }
    checkForDesktopUpdate('day').catch((error) => console.error(error));
  }, wait);
}

async function checkForDesktopUpdate(phase = 'login') {
  const kind = phase === 'day' ? 'day' : 'login';
  if (updateCheckInFlight) return { status: 'skipped' };
  if (kind === 'login' && updateLoginChecked) return { status: 'skipped' };
  if (kind === 'day' && updateDayChecked) return { status: 'skipped' };

  updateCheckInFlight = true;
  try {
    const result = await fetchLatestVersion(currentAuthBase(), { platform: process.platform });
    if (kind === 'login') {
      updateLoginChecked = true;
      scheduleUpdateDayCheck();
    } else {
      updateDayChecked = true;
    }
    if (!result || !result.ok) {
      if (result && result.status && result.status !== 404) {
        console.error('latest-version check failed', result.status, result.body && result.body.code);
      }
      return { status: 'no-update', httpStatus: result && result.status, phase: kind };
    }
    const body = result.body || {};
    const remoteVersion = body.businessVersion != null ? String(body.businessVersion).trim() : '';
    const downloadUrl = body.downloadUrl != null ? String(body.downloadUrl).trim() : '';
    const localVersion = app.getVersion();
    if (!remoteVersion || !downloadUrl || !isNewerVersion(remoteVersion, localVersion)) {
      return { status: 'no-update', phase: kind };
    }

    const { response } = await askUser({
      type: 'info',
      buttons: ['打开下载', '稍后'],
      defaultId: 0,
      cancelId: 1,
      noLink: true,
      title: '发现新版本',
      message: `发现新版本 ${remoteVersion}`,
      detail: `当前版本 ${localVersion}。将用系统默认浏览器打开下载链接，请自行安装。`,
    });
    if (response !== 0) {
      return { status: 'deferred', remoteVersion, phase: kind };
    }
    try {
      await shell.openExternal(downloadUrl);
      return { status: 'opened', remoteVersion, phase: kind };
    } catch (error) {
      console.error(error);
      await askUser({
        type: 'error',
        buttons: ['知道了'],
        defaultId: 0,
        noLink: true,
        title: '打开下载失败',
        message: '无法打开系统浏览器。',
        detail: error && error.message ? String(error.message) : '请稍后重试或手动复制下载地址。',
      });
      return { status: 'failed', phase: kind };
    }
  } finally {
    updateCheckInFlight = false;
  }
}

function setupUpdateIpc() {
  if (updateIpcReady) return;
  updateIpcReady = true;
  ipcMain.handle('updates:check', async (event) => {
    assertBatchIpcSender(event);
    return checkForDesktopUpdate('login');
  });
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

function clearRefreshTimer() {
  if (refreshTimer != null) {
    clearTimeout(refreshTimer);
    refreshTimer = null;
  }
}

function clearClientTokens() {
  clearRefreshTimer();
  clientAccessToken = '';
  clientRefreshToken = '';
  clientExpiresAt = '';
  clientSessionExpiresAt = '';
}

function notifyRendererTokensUpdated(body) {
  if (!mainWindow || mainWindow.isDestroyed()) return;
  const source = body && typeof body === 'object' ? body : {};
  mainWindow.webContents.send('auth:tokens-updated', {
    accessToken: source.accessToken != null ? String(source.accessToken) : '',
    refreshToken: source.refreshToken != null ? String(source.refreshToken) : '',
    // Callers pass already-normalized Beijing (+08:00) timestamps.
    expiresAt: source.expiresAt != null ? String(source.expiresAt) : '',
    sessionExpiresAt: source.sessionExpiresAt != null ? String(source.sessionExpiresAt) : '',
  });
}

function rememberClientTokens(body) {
  const source = body && typeof body === 'object' ? body : {};
  const accessToken = source.accessToken != null ? String(source.accessToken).trim() : '';
  const refreshToken = source.refreshToken != null ? String(source.refreshToken).trim() : '';
  if (!accessToken) {
    clearClientTokens();
    return;
  }
  clientAccessToken = accessToken;
  clientRefreshToken = refreshToken;
  clientExpiresAt = toBeijingIso(source.expiresAt) || String(source.expiresAt || '').trim();
  clientSessionExpiresAt = toBeijingIso(source.sessionExpiresAt) || String(source.sessionExpiresAt || '').trim();
  scheduleTokenRefresh(clientExpiresAt);
}

function scheduleTokenRefresh(expiresAt) {
  clearRefreshTimer();
  const delay = refreshDelayMs(expiresAt);
  if (delay == null) return;
  if (delay <= 0) {
    refreshClientSession().catch((error) => console.error(error));
    return;
  }
  const wait = delay > MAX_TIMER_MS ? MAX_TIMER_MS : delay;
  refreshTimer = setTimeout(() => {
    refreshTimer = null;
    if (delay > MAX_TIMER_MS) {
      scheduleTokenRefresh(expiresAt);
      return;
    }
    refreshClientSession().catch((error) => console.error(error));
  }, wait);
}

async function refreshClientSession() {
  if (refreshInFlight) return refreshInFlight;
  if (!clientRefreshToken) {
    return { ok: false, status: 401, body: { code: 'SESSION_EXPIRED', message: '平台会话已失效，请重新登录。' } };
  }
  const idempotencyKey = newIdempotencyKey();
  refreshInFlight = postRefresh(
    currentAuthBase(),
    { refreshToken: clientRefreshToken },
    20000,
    idempotencyKey,
  ).then((result) => {
    if (result && result.ok && result.body) {
      rememberClientTokens(result.body);
      notifyRendererTokensUpdated({
        accessToken: clientAccessToken,
        refreshToken: clientRefreshToken,
        expiresAt: clientExpiresAt,
        sessionExpiresAt: clientSessionExpiresAt,
      });
      return result;
    }
    console.error('client token refresh failed', result && result.status, result && result.body && result.body.code);
    return result;
  }).finally(() => {
    refreshInFlight = null;
  });
  return refreshInFlight;
}

function identityFromLogin(body, form) {
  const source = body && typeof body === 'object' ? body : {};
  const input = form && typeof form === 'object' ? form : {};
  return {
    tenantId: source.tenantId != null ? String(source.tenantId) : '',
    userId: source.userId != null ? String(source.userId) : '',
    tenantName: input.tenantName != null ? String(input.tenantName).trim() : '',
    account: input.account != null ? String(input.account).trim() : '',
  };
}

async function pauseBatchOnAuthLoss() {
  if (!batchManager) return;
  try {
    // Kill the in-flight worker so the window stays responsive, but keep queued
    // files so the same account can resume after re-login.
    await batchManager.requestPauseAll();
  } catch (error) {
    console.error('pause batch on auth loss failed', error);
  }
}

async function destroyBatchesForQuit() {
  if (!batchManager) return;
  try {
    await batchManager.clearAll();
  } catch (error) {
    console.error('clear batch on quit failed', error);
  }
  sessionIdentity = null;
}

/**
 * @param {{ batchMode?: 'pause' | 'stop' | 'none' }} [options]
 * pause: session expiry / logout — keep unfinished work for same-account resume
 * stop: closing the app — destroy batch state (no resume after relaunch)
 * none: tokens only (batch already handled)
 */
async function logoutClientSession(options = {}) {
  const batchMode = options.batchMode || 'pause';
  if (batchMode === 'pause') {
    await pauseBatchOnAuthLoss();
  } else if (batchMode === 'stop') {
    await destroyBatchesForQuit();
  }
  clearUpdateDayTimer();
  updateLoginChecked = false;
  updateDayChecked = false;
  loginAtMs = 0;
  const accessToken = clientAccessToken;
  clearClientTokens();
  if (batchMode === 'stop') {
    sessionIdentity = null;
  }
  if (!accessToken) return;
  try {
    const result = await deleteSession(currentAuthBase(), { accessToken }, 5000);
    if (!result.ok && !result.skipped) {
      console.error('client session logout failed', result.status, result.body && result.body.code);
    }
  } catch (error) {
    console.error(error);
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
    const data = payload && typeof payload === 'object' ? { ...payload } : {};
    if (sessionIdentity) {
      data.owner = sessionIdentity;
    }
    return batchManager.startBatch(data);
  });
  ipcMain.handle('batch:getStatus', async (event) => {
    assertBatchIpcSender(event);
    return batchManager.getStatus();
  });
  ipcMain.handle('batch:dismiss', async (event, payload) => {
    assertBatchIpcSender(event);
    const id = payload && payload.id;
    if (!id) throw new Error('缺少批次 id');
    return batchManager.dismissBatch(id);
  });
  ipcMain.handle('batch:stopAll', async (event) => {
    assertBatchIpcSender(event);
    await batchManager.requestStopAll('logout');
    return batchManager.getStatus();
  });
  ipcMain.handle('batch:pauseAll', async (event) => {
    assertBatchIpcSender(event);
    await batchManager.requestPauseAll();
    return batchManager.getStatus();
  });
  ipcMain.handle('batch:resumeAll', async (event) => {
    assertBatchIpcSender(event);
    return batchManager.resumeAll();
  });
  ipcMain.handle('batch:discardUnfinished', async (event) => {
    assertBatchIpcSender(event);
    return batchManager.discardUnfinished();
  });
  ipcMain.handle('batch:resolveAfterLogin', async (event, payload) => {
    assertBatchIpcSender(event);
    const identity = payload && typeof payload === 'object' ? payload : {};
    sessionIdentity = identityFromLogin(identity, identity);
    return batchManager.resolveOwnerAfterLogin(sessionIdentity);
  });
}

function loginStore(event, base) {
  if (!backend || !mainWindow || mainWindow.isDestroyed() || event.sender !== mainWindow.webContents
    || !event.senderFrame || event.senderFrame !== event.sender.mainFrame
    || event.senderFrame.url !== new URL('app/login.html', backend.baseUrl).href) {
    throw new Error('仅允许桌面登录页访问');
  }
  if (!['win32', 'darwin'].includes(process.platform)) return null;
  return savedLogins(app.getPath('userData'), base, safeStorage);
}

ipcMain.handle('auth:saved', event => {
  try { return loginStore(event, currentAuthBase())?.list() || null; } catch { return null; }
});
ipcMain.handle('auth:forget', (event, id) => {
  try { return loginStore(event, currentAuthBase())?.forget(id) || null; } catch { return null; }
});

ipcMain.handle('auth:login', async (event, body, options) => {
  const base = currentAuthBase();
  const store = loginStore(event, base);
  if (options?.savedId) {
    try {
      body = store.fill(body, options.savedId);
    } catch {
      return { ok: false, status: 400, body: { message: '已保存的密码不可用，请重新输入。' } };
    }
  }
  const result = await postLogin(base, body);
  if (result && result.ok) {
    if (store && typeof options?.remember === 'boolean') {
      try {
        store.update(body, options.remember, result);
      } catch {
        dialog.showErrorBox('记住密码未生效', '无法更新本机记录，原有密码可能仍保留。请检查系统加密和存储权限。');
      }
    }
    rememberClientTokens(result.body);
    // Owner compare/clear happens in batch:resolveAfterLogin so we do not
    // overwrite the paused-batch owner before same/different-account checks.
    sessionIdentity = identityFromLogin(result.body, body);
    loginAtMs = Date.now();
    updateLoginChecked = false;
    updateDayChecked = false;
    clearUpdateDayTimer();
    if (result.body && typeof result.body === 'object') {
      result.body = {
        ...result.body,
        expiresAt: toBeijingIso(result.body.expiresAt) || result.body.expiresAt,
        sessionExpiresAt: toBeijingIso(result.body.sessionExpiresAt) || result.body.sessionExpiresAt,
      };
    }
  } else {
    clearClientTokens();
    loginAtMs = 0;
  }
  return result;
});

ipcMain.handle('auth:logout', async () => {
  await logoutClientSession({ batchMode: 'pause' });
  return { ok: true };
});

ipcMain.handle('auth:verify', async () => {
  if (!clientAccessToken) {
    return {
      ok: false,
      status: 401,
      body: { code: 'SESSION_EXPIRED', message: '平台会话已失效，请重新登录。' },
    };
  }
  const result = await postVerify(currentAuthBase(), { accessToken: clientAccessToken });
  if (result && result.ok && result.body) {
    const expiresAt = toBeijingIso(result.body.expiresAt) || result.body.expiresAt;
    result.body = { ...result.body, expiresAt };
    if (expiresAt) {
      clientExpiresAt = String(expiresAt).trim();
      scheduleTokenRefresh(clientExpiresAt);
    }
  }
  return result;
});

ipcMain.handle('auth:refresh', async () => refreshClientSession());

function clearMacQuarantineBestEffort() {
  // 无法在「已损坏」对话框出现之前用 sudo 清隔离（那时进程还没起来）。
  // 应用一旦能启动，对 .app 执行 xattr -cr（通常不需要 sudo）可清掉企业微信等带来的隔离标记。
  if (process.platform !== 'darwin' || !app.isPackaged) return;
  try {
    const exePath = app.getPath('exe');
    // .../App.app/Contents/MacOS/<bin> -> App.app
    const appBundle = path.resolve(exePath, '..', '..', '..');
    if (!appBundle.endsWith('.app')) return;
    execFileSync('/usr/bin/xattr', ['-cr', appBundle], {
      stdio: 'ignore',
      timeout: 20000,
    });
  } catch (error) {
    console.error('xattr clear quarantine skipped', error && error.message ? error.message : error);
  }
}

async function boot() {
  clearMacQuarantineBestEffort();
  createWindow();
  setupBatchIpc();
  setupUpdateIpc();
  try {
    backend = await startLocalBackend({ env: { GARMENT_AUTH_BASE_URL: currentAuthBase() } });
    if (!mainWindow) return;
    await mainWindow.loadURL(new URL('app/login.html', backend.baseUrl).href);
    showWindow();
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
      await batchManager.clearAll();
    } catch (error) {
      console.error(error);
    }
  }
  sessionIdentity = null;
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
    if (stopping) return;
    event.preventDefault();
    // Close window / quit: kill all batch work immediately, no confirm dialog.
    logoutClientSession({ batchMode: 'stop' })
      .catch((error) => console.error(error))
      .then(() => stopBackend())
      .catch((error) => console.error(error))
      .finally(() => app.exit(0));
  });

  app.on('window-all-closed', () => {
    if (process.platform !== 'darwin') app.quit();
  });

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) boot();
  });
}

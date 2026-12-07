'use strict';

const path = require('path');
const fs = require('fs');

function tryGetElectronApp() {
  try {
    // Optional: smoke script runs under plain Node without electron.app.
    // eslint-disable-next-line global-require, import/no-extraneous-dependencies
    const electron = require('electron');
    return electron.app || null;
  } catch {
    return null;
  }
}

function repoRootFromElectronDir() {
  // desktop/electron/lib -> repo root
  return path.resolve(__dirname, '..', '..', '..');
}

function findBackendExe(resourcesRoot) {
  const candidates = [
    path.join(resourcesRoot, 'backend', 'GarmentWorkbenchBackend', 'GarmentWorkbenchBackend.exe'),
    path.join(resourcesRoot, 'backend', 'GarmentWorkbenchBackend.exe'),
    path.join(resourcesRoot, 'backend', 'GarmentWorkbenchBackend', 'GarmentWorkbenchBackend'),
  ];
  return candidates.find((p) => fs.existsSync(p)) || null;
}

function resolveWorkshopRoots() {
  const app = tryGetElectronApp();
  if (app && app.isPackaged) {
    const root = process.resourcesPath;
    const backendExe = findBackendExe(root);
    return {
      mode: 'packaged',
      serviceRoot: path.join(root, 'plugin-service'),
      webRoot: path.join(root, 'plugin-web', 'app'),
      launchPy: path.join(root, 'plugin-service', 'launch.py'),
      backendExe,
    };
  }

  const repo = repoRootFromElectronDir();
  const localBackend = path.join(
    repo,
    'desktop',
    'electron',
    'backend-dist',
    'GarmentWorkbenchBackend',
    process.platform === 'win32' ? 'GarmentWorkbenchBackend.exe' : 'GarmentWorkbenchBackend',
  );
  return {
    mode: 'dev',
    serviceRoot: path.join(repo, 'src', 'plugin-service'),
    webRoot: path.join(repo, 'src', 'plugin-web', 'app'),
    launchPy: path.join(repo, 'src', 'plugin-service', 'launch.py'),
    backendExe: fs.existsSync(localBackend) ? localBackend : null,
  };
}

function resolvePythonExecutable() {
  if (process.env.GARMENT_PYTHON) return process.env.GARMENT_PYTHON;
  if (process.platform === 'win32') return 'py';
  return 'python3';
}

function resolveBackendCommand(roots) {
  if (process.env.GARMENT_BACKEND_EXE && fs.existsSync(process.env.GARMENT_BACKEND_EXE)) {
    return process.env.GARMENT_BACKEND_EXE;
  }
  if (roots.backendExe && fs.existsSync(roots.backendExe)) {
    return roots.backendExe;
  }
  return null;
}

function assertWorkshopPresent(roots) {
  const backendExe = resolveBackendCommand(roots);
  if (backendExe) return;
  if (!fs.existsSync(roots.launchPy)) {
    throw new Error(
      `找不到本机后端（内置 exe 或 launch.py）。packaged 请先构建无模型后端；开发态需要 Python。\n尝试过的 launch.py：${roots.launchPy}`,
    );
  }
  if (!fs.existsSync(path.join(roots.webRoot, 'index.html'))) {
    throw new Error(`找不到本地页面：${path.join(roots.webRoot, 'index.html')}`);
  }
}

module.exports = {
  resolveWorkshopRoots,
  resolvePythonExecutable,
  resolveBackendCommand,
  assertWorkshopPresent,
  findBackendExe,
};

/**
 * Build macOS installer (dmg + zip) with the local no-model backend.
 * Must run on macOS: PyInstaller backend and electron-builder mac targets are host-native.
 */
import { spawn } from 'child_process';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const electronRoot = path.resolve(__dirname, '..');

function run(command, args) {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, {
      cwd: electronRoot,
      stdio: 'inherit',
      shell: process.platform === 'win32',
      env: {
        ...process.env,
        CSC_IDENTITY_AUTO_DISCOVERY: process.env.CSC_IDENTITY_AUTO_DISCOVERY || 'false',
        ELECTRON_MIRROR: process.env.ELECTRON_MIRROR || 'https://npmmirror.com/mirrors/electron/',
        ELECTRON_BUILDER_BINARIES_MIRROR:
          process.env.ELECTRON_BUILDER_BINARIES_MIRROR
          || 'https://npmmirror.com/mirrors/electron-builder-binaries/',
      },
    });
    child.on('exit', (code) => (code === 0 ? resolve() : reject(new Error(`exit ${code}`))));
    child.on('error', reject);
  });
}

async function main() {
  if (process.platform !== 'darwin') {
    console.error(
      [
        'Mac 安装包必须在 macOS 上打包。',
        '原因：',
        '1) 内置后端是 PyInstaller 产物，只能打当前系统的二进制；',
        '2) electron-builder 的 dmg/app 目标需要在 macOS 上构建。',
        '',
        '在 Mac 上执行：',
        '  cd desktop/electron',
        '  npm install',
        '  npm run pack:mac',
        '',
        'Windows 安装包请用：npm run pack:win',
      ].join('\n'),
    );
    process.exit(1);
  }

  const exe = path.join(
    electronRoot,
    'backend-dist',
    'GarmentWorkbenchBackend',
    'GarmentWorkbenchBackend',
  );
  console.log('Building no-model backend for macOS...');
  await run('node', ['scripts/build-backend.mjs']);
  if (!fs.existsSync(exe)) {
    throw new Error(`still missing backend binary: ${exe}`);
  }
  assertMacBackendPython(
    path.join(electronRoot, 'backend-dist', 'GarmentWorkbenchBackend'),
  );

  // Current host arch (arm64 on Apple Silicon, x64 on Intel).
  await run('npx', ['electron-builder', '--mac', 'dmg', 'zip']);
  assertPythonInsidePackedApp();
  console.log('packaged -> release/*.dmg and release/*.zip');
}

function assertMacBackendPython(backendRoot) {
  const pythonLib = path.join(backendRoot, '_internal', 'Python');
  if (!fs.existsSync(pythonLib)) {
    throw new Error(
      `打包前检查失败：缺少 ${pythonLib}。这会导致安装后 PYI-1787 / 本机服务未就绪。`,
    );
  }
  const st = fs.lstatSync(pythonLib);
  if (st.isSymbolicLink()) {
    throw new Error(
      `${pythonLib} 仍是符号链接。请确认 build-backend 已用 dereference 复制。`,
    );
  }
}

function assertPythonInsidePackedApp() {
  const releaseRoot = path.join(electronRoot, 'release');
  if (!fs.existsSync(releaseRoot)) {
    throw new Error('release/ missing after electron-builder');
  }
  const appDirs = [];
  for (const name of fs.readdirSync(releaseRoot)) {
    const full = path.join(releaseRoot, name);
    if (!fs.statSync(full).isDirectory()) continue;
    if (!name.startsWith('mac')) continue;
    for (const child of fs.readdirSync(full)) {
      if (child.endsWith('.app')) appDirs.push(path.join(full, child));
    }
  }
  if (!appDirs.length) {
    throw new Error('未找到 release/mac*/**.app，无法校验内置 Python 库');
  }
  for (const appDir of appDirs) {
    const pythonLib = path.join(
      appDir,
      'Contents',
      'Resources',
      'backend',
      'GarmentWorkbenchBackend',
      '_internal',
      'Python',
    );
    if (!fs.existsSync(pythonLib)) {
      throw new Error(
        `打包后 .app 内缺少 Python 动态库：${pythonLib}（对应用户侧 PYI-1787）`,
      );
    }
    console.log(`Verified Python inside app -> ${pythonLib}`);
  }
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});

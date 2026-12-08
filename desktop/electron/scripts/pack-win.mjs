/**
 * Build Windows NSIS installer with the local no-model backend.
 * Must run on Windows (PyInstaller + NSIS are host-native for this project).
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
  if (process.platform !== 'win32') {
    console.error(
      [
        'Windows 安装包必须在 Windows 上打包。',
        '在 Windows 上执行：',
        '  cd desktop/electron',
        '  npm install',
        '  npm run pack:win',
        '',
        'Mac 安装包请用：npm run pack:mac',
      ].join('\n'),
    );
    process.exit(1);
  }

  const exe = path.join(
    electronRoot,
    'backend-dist',
    'GarmentWorkbenchBackend',
    'GarmentWorkbenchBackend.exe',
  );
  console.log('Building no-model backend for Windows...');
  await run('node', ['scripts/build-backend.mjs']);
  if (!fs.existsSync(exe)) {
    throw new Error(`still missing backend exe: ${exe}`);
  }

  const ico = path.join(electronRoot, 'resources', 'icon.ico');
  if (!fs.existsSync(ico)) {
    console.log('Generating resources/icon.ico ...');
    await run('powershell', [
      '-NoProfile',
      '-ExecutionPolicy',
      'Bypass',
      '-File',
      path.join(electronRoot, 'scripts', 'gen-win-icon.ps1'),
    ]);
  }
  if (!fs.existsSync(ico)) {
    throw new Error(`missing Windows icon: ${ico}`);
  }

  try {
    await run('npx', ['electron-builder', '--win', 'nsis', '--x64']);
    console.log('packaged -> release/JOMALL裁片工坊安装包.exe');
  } catch (error) {
    console.warn(`pack to release/ failed (${error.message}); retrying release-publish/`);
    await run('npx', [
      'electron-builder',
      '--win',
      'nsis',
      '--x64',
      '--config.directories.output=release-publish',
    ]);
    console.log('packaged -> release-publish/JOMALL裁片工坊安装包.exe');
  }
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});

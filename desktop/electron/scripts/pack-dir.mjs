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
        CSC_IDENTITY_AUTO_DISCOVERY: 'false',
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
  const exe = path.join(
    electronRoot,
    'backend-dist',
    'GarmentWorkbenchBackend',
    process.platform === 'win32' ? 'GarmentWorkbenchBackend.exe' : 'GarmentWorkbenchBackend',
  );
  if (!fs.existsSync(exe)) {
    console.log('backend-dist missing; building no-model backend first...');
    await run('node', ['scripts/build-backend.mjs']);
  }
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
  // Prefer release/; if locked by another process, fall back to release-q42/.
  try {
    await run('npx', ['electron-builder', '--win', 'dir', '--x64']);
    console.log('packaged -> release/win-unpacked');
  } catch (error) {
    console.warn(`pack to release/ failed (${error.message}); retrying release-q42/`);
    await run('npx', [
      'electron-builder',
      '--win',
      'dir',
      '--x64',
      '--config.directories.output=release-q42',
    ]);
    console.log('packaged -> release-q42/win-unpacked');
  }
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});

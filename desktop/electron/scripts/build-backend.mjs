import { spawn } from 'child_process';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const electronRoot = path.resolve(__dirname, '..');
const repoRoot = path.resolve(electronRoot, '..', '..');
const serviceRoot = path.join(repoRoot, 'src', 'plugin-service');
const outDir = path.join(electronRoot, 'backend-dist');

function run(command, args, cwd) {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, {
      cwd,
      stdio: 'inherit',
      shell: process.platform === 'win32',
    });
    child.on('exit', (code) => {
      if (code === 0) resolve();
      else reject(new Error(`${command} ${args.join(' ')} exited ${code}`));
    });
    child.on('error', reject);
  });
}

async function main() {
  const py = process.env.GARMENT_PYTHON || (process.platform === 'win32' ? 'py' : 'python3');
  const pyArgs = process.platform === 'win32' && py === 'py'
    ? ['-3', 'tools/build_backend_no_model.py']
    : ['tools/build_backend_no_model.py'];

  const pipPrefix = process.platform === 'win32' && py === 'py' ? ['-3', '-m', 'pip'] : ['-m', 'pip'];

  console.log('Installing runtime + PyInstaller pins...');
  await run(py, [...pipPrefix, 'install', '-r', 'requirements.txt'], serviceRoot);
  await run(py, [...pipPrefix, 'install', '-r', 'requirements-build.txt'], serviceRoot);

  console.log('Verifying numpy import in build Python...');
  await run(
    py,
    process.platform === 'win32' && py === 'py'
      ? ['-3', '-c', 'import numpy, PIL, cv2, flask, psd_tools, onnxruntime, psutil; print("backend deps ok", numpy.__version__)']
      : ['-c', 'import numpy, PIL, cv2, flask, psd_tools, onnxruntime, psutil; print("backend deps ok", numpy.__version__)'],
    serviceRoot,
  );

  console.log('Building no-model backend...');
  await run(py, pyArgs, serviceRoot);

  const tag = `${process.platform}-${process.arch === 'x64' ? 'amd64' : process.arch}`;
  // build script uses platform.machine().lower(); on Windows x64 this is often amd64
  const candidates = [
    path.join(serviceRoot, 'build', `electron-no-model-win32-amd64`, 'dist', 'GarmentWorkbenchBackend'),
    path.join(serviceRoot, 'build', `electron-no-model-${process.platform}-amd64`, 'dist', 'GarmentWorkbenchBackend'),
    path.join(serviceRoot, 'build', `electron-no-model-${tag}`, 'dist', 'GarmentWorkbenchBackend'),
  ];
  // Also scan build folder
  const buildRoot = path.join(serviceRoot, 'build');
  if (fs.existsSync(buildRoot)) {
    for (const name of fs.readdirSync(buildRoot)) {
      if (!name.startsWith('electron-no-model-')) continue;
      candidates.push(path.join(buildRoot, name, 'dist', 'GarmentWorkbenchBackend'));
    }
  }
  const source = candidates.find((p) => fs.existsSync(path.join(p, process.platform === 'win32' ? 'GarmentWorkbenchBackend.exe' : 'GarmentWorkbenchBackend')));
  if (!source) {
    throw new Error(`backend dist not found; searched:\n${candidates.join('\n')}`);
  }

  fs.rmSync(outDir, { recursive: true, force: true });
  fs.mkdirSync(outDir, { recursive: true });
  const target = path.join(outDir, 'GarmentWorkbenchBackend');
  fs.cpSync(source, target, { recursive: true });
  console.log(`Copied backend -> ${target}`);
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});

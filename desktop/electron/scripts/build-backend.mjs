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

  // Use a script file (not python -c): Windows spawn(..., shell:true) splits -c code on spaces.
  console.log('Verifying backend deps in build Python...');
  await run(
    py,
    process.platform === 'win32' && py === 'py'
      ? ['-3', 'tools/verify_backend_deps.py']
      : ['tools/verify_backend_deps.py'],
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
  // macOS PyInstaller often leaves `_internal/Python` as a symlink into a
  // framework. electron-builder / zip / 企业微信传文件后符号链接易断裂，
  // 运行时报 PYI-1787 Failed to load Python shared library (... no such file)。
  // 复制时展开为真实文件，避免装进 .app 后丢库。
  fs.cpSync(source, target, {
    recursive: true,
    dereference: process.platform === 'darwin',
  });
  assertBundledPythonRuntime(target);
  console.log(`Copied backend -> ${target}`);
}

function assertBundledPythonRuntime(backendRoot) {
  if (process.platform === 'win32') {
    const exe = path.join(backendRoot, 'GarmentWorkbenchBackend.exe');
    if (!fs.existsSync(exe)) throw new Error(`missing Windows backend exe: ${exe}`);
    return;
  }
  const internal = path.join(backendRoot, '_internal');
  const named = path.join(internal, 'Python');
  let hit = null;
  if (fs.existsSync(named)) {
    const st = fs.lstatSync(named);
    if (st.isSymbolicLink()) {
      const dest = fs.realpathSync(named);
      if (!fs.existsSync(dest)) {
        throw new Error(`backend _internal/Python is a broken symlink -> ${dest}`);
      }
    }
    hit = named;
  } else if (fs.existsSync(internal)) {
    for (const name of fs.readdirSync(internal)) {
      if (/^libpython.+\.dylib$/i.test(name) || /^libpython.+\.so(\.|$)/i.test(name)) {
        hit = path.join(internal, name);
        break;
      }
    }
  }
  if (!hit) {
    throw new Error(
      `mac/linux backend missing Python shared library under ${internal} `
      + '(expected _internal/Python or libpython*.dylib). Re-run PyInstaller on this OS.',
    );
  }
  console.log(`Verified bundled Python runtime -> ${hit}`);
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});

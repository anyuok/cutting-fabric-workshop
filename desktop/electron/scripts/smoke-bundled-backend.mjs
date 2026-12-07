import { createRequire } from 'module';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const require = createRequire(import.meta.url);
const { startLocalBackend, probeLocal } = require('../lib/backend.js');
const { resolveWorkshopRoots, resolveBackendCommand } = require('../lib/paths.js');
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(__dirname, '..', '..', '..');

async function main() {
  const roots = resolveWorkshopRoots();
  const backendExe = resolveBackendCommand(roots);
  const result = {
    ok: false,
    via: null,
    backendExe,
    homeOk: false,
    healthOk: false,
    processStopped: false,
    errors: [],
  };
  if (!backendExe) {
    result.errors.push('backend exe not found; run npm run build:backend first');
    write(result);
    process.exitCode = 1;
    return;
  }

  let backend;
  try {
    backend = await startLocalBackend({ timeoutMs: 120000 });
    result.via = backend.via;
    result.homeOk = await probeLocal(backend.port);
    result.healthOk = result.homeOk;
    await backend.stop();
    result.processStopped = !(await probeLocal(backend.port, 800));
    result.ok = result.via === 'bundled-exe' && result.homeOk && result.processStopped;
  } catch (error) {
    result.errors.push(error.message || String(error));
    if (backend) {
      try { await backend.stop(); } catch { /* ignore */ }
    }
  }
  write(result);
  if (!result.ok) process.exitCode = 1;
}

function write(result) {
  const outDir = path.join(repoRoot, 'reviews', '2026-12-07-electron-desktop');
  fs.mkdirSync(outDir, { recursive: true });
  const outFile = path.join(outDir, 'smoke-bundled-backend.json');
  fs.writeFileSync(outFile, `${JSON.stringify(result, null, 2)}\n`, 'utf8');
  console.log(JSON.stringify(result, null, 2));
  console.log(`wrote ${outFile}`);
}

main();

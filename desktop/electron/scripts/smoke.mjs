import { createRequire } from 'module';
import http from 'http';
import path from 'path';
import { fileURLToPath } from 'url';

const require = createRequire(import.meta.url);
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const { startLocalBackend, probeLocal } = require('../lib/backend.js');

function getJson(port, urlPath) {
  return new Promise((resolve, reject) => {
    const req = http.get(
      { host: '127.0.0.1', port, path: urlPath, family: 4, timeout: 10000 },
      (res) => {
        const chunks = [];
        res.on('data', (c) => chunks.push(c));
        res.on('end', () => {
          resolve({
            status: res.statusCode,
            body: Buffer.concat(chunks).toString('utf8'),
          });
        });
      },
    );
    req.on('error', reject);
    req.on('timeout', () => {
      req.destroy();
      reject(new Error(`timeout ${urlPath}`));
    });
  });
}

async function main() {
  const result = {
    ok: false,
    port: null,
    homeOk: false,
    appJsOk: false,
    processStopped: false,
    errors: [],
  };

  let backend;
  try {
    backend = await startLocalBackend({ timeoutMs: 120000 });
    result.port = backend.port;
    result.homeOk = await probeLocal(backend.port);
    const health = await getJson(backend.port, '/api/health');
    let healthJson = null;
    try {
      healthJson = JSON.parse(health.body);
    } catch {
      healthJson = null;
    }
    result.healthOk = health.status === 200 && healthJson && healthJson.ok === true && healthJson.local === true;
    const appJs = await getJson(backend.port, '/app/main.js');
    result.appJsOk = appJs.status === 200 && appJs.body.includes('function');
    // PSD import route must exist (no-model path); do not require a sample file here.
    const missing = await getJson(backend.port, '/api/psd/import');
    result.psdRoutePresent = missing.status === 405 || missing.status === 400 || missing.status === 415 || missing.status === 200;
    await backend.stop();
    result.processStopped = !(await probeLocal(backend.port, 800));
    result.ok = result.homeOk && result.healthOk && result.appJsOk && result.processStopped;
  } catch (error) {
    result.errors.push(error.message || String(error));
    if (backend) {
      try {
        await backend.stop();
      } catch {
        /* ignore */
      }
    }
  }

  const outDir = path.resolve(__dirname, '..', '..', '..', 'reviews', '2026-12-07-electron-desktop');
  const fs = await import('fs');
  fs.mkdirSync(outDir, { recursive: true });
  const outFile = path.join(outDir, 'smoke.json');
  fs.writeFileSync(outFile, `${JSON.stringify(result, null, 2)}\n`, 'utf8');
  console.log(JSON.stringify(result, null, 2));
  console.log(`wrote ${outFile}`);
  if (!result.ok) process.exitCode = 1;
}

main();

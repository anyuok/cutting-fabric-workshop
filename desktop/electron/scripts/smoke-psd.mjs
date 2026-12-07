import { createRequire } from 'module';
import fs from 'fs';
import http from 'http';
import path from 'path';
import { fileURLToPath } from 'url';

const require = createRequire(import.meta.url);
const { startLocalBackend } = require('../lib/backend.js');
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(__dirname, '..', '..', '..');

function findPsd() {
  if (process.env.GARMENT_SMOKE_PSD && fs.existsSync(process.env.GARMENT_SMOKE_PSD)) {
    return process.env.GARMENT_SMOKE_PSD;
  }
  // Reproducible fixtures only: repo-local paths. No machine-absolute defaults.
  const roots = [
    path.join(repoRoot, 'desktop', 'electron', 'fixtures'),
    path.join(repoRoot, 'src', 'plugin-service', 'local_data'),
  ];
  for (const root of roots) {
    if (!fs.existsSync(root)) continue;
    const stack = [root];
    while (stack.length) {
      const cur = stack.pop();
      let entries = [];
      try {
        entries = fs.readdirSync(cur, { withFileTypes: true });
      } catch {
        continue;
      }
      for (const entry of entries) {
        const full = path.join(cur, entry.name);
        if (entry.isDirectory()) stack.push(full);
        else if (entry.isFile() && entry.name.toLowerCase().endsWith('.psd')) return full;
      }
    }
  }
  return null;
}

function postMultipart(port, filePath) {
  const buf = fs.readFileSync(filePath);
  const boundary = `----desk${Date.now()}`;
  const name = path.basename(filePath);
  const body = Buffer.concat([
    Buffer.from(
      `--${boundary}\r\nContent-Disposition: form-data; name="file"; filename="${name}"\r\nContent-Type: application/octet-stream\r\n\r\n`,
    ),
    buf,
    Buffer.from(`\r\n--${boundary}--\r\n`),
  ]);
  return new Promise((resolve, reject) => {
    const req = http.request(
      {
        host: '127.0.0.1',
        port,
        path: '/api/psd/import',
        method: 'POST',
        family: 4,
        headers: {
          'Content-Type': `multipart/form-data; boundary=${boundary}`,
          'Content-Length': body.length,
        },
      },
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
    req.write(body);
    req.end();
  });
}

async function main() {
  const psd = findPsd();
  const out = {
    skipped: !psd,
    psd,
    ok: false,
    status: null,
    regions: null,
    error: null,
  };
  if (!psd) {
    out.note = 'NO_PSD_SAMPLE: set GARMENT_SMOKE_PSD or place a .psd under desktop/electron/fixtures/';
  } else {
    let backend;
    try {
      backend = await startLocalBackend({ timeoutMs: 120000 });
      const result = await postMultipart(backend.port, psd);
      out.status = result.status;
      try {
        const json = JSON.parse(result.body);
        out.regions = Array.isArray(json.regions) ? json.regions.length : null;
        out.autoCount = json.auto_count ?? null;
        out.width = json.width ?? null;
        out.height = json.height ?? null;
        out.ok = result.status === 200 && (
          (out.regions !== null && out.regions > 0)
          || (typeof out.autoCount === 'number' && out.autoCount > 0)
        );
      } catch (error) {
        out.parseError = error.message || String(error);
        out.bodyHead = result.body.slice(0, 200);
        out.ok = false;
      }
      await backend.stop();
    } catch (error) {
      out.error = error.message || String(error);
      if (backend) await backend.stop();
    }
  }
  const outDir = path.join(repoRoot, 'reviews', '2026-12-07-electron-desktop');
  fs.mkdirSync(outDir, { recursive: true });
  const outFile = path.join(outDir, 'smoke-psd.json');
  fs.writeFileSync(outFile, `${JSON.stringify(out, null, 2)}\n`, 'utf8');
  console.log(JSON.stringify(out, null, 2));
  console.log(`wrote ${outFile}`);
  if (out.skipped) process.exitCode = 0;
  else if (!out.ok) process.exitCode = 1;
}

main();

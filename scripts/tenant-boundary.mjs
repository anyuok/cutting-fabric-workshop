#!/usr/bin/env node
/**
 * 跨租户越权冒烟脚本。
 *
 * 读取 tests/tenant-boundary/cases.json：
 * {
 *   "baseUrl": "http://localhost:8080",
 *   "tenantA": { "id": "1", "token": "..." },
 *   "tenantB": { "id": "2", "token": "..." },
 *   "cases": [
 *     { "name": "A 创建的资源 B 不可见", "method": "GET", "path": "/api/v1/demo/items/1", "expectA": [200], "expectB": [403, 404] }
 *   ]
 * }
 *
 * 说明：这是骨架脚本，必须由插件作者按真实资源补 cases；空 cases 只做提示。
 */
import fs from 'node:fs';
import path from 'node:path';
import http from 'node:http';
import https from 'node:https';

function argValue(name, fallback) {
  const index = process.argv.indexOf(name);
  return index > -1 ? process.argv[index + 1] : fallback;
}

const root = path.resolve(process.cwd(), argValue('--root', '.'));
const strict = process.argv.includes('--strict');
const casesFile = path.join(root, 'tests', 'tenant-boundary', 'cases.json');

if (!fs.existsSync(casesFile)) {
  console.error(`[ERROR] 缺少 ${casesFile}`);
  process.exit(1);
}

const config = JSON.parse(fs.readFileSync(casesFile, 'utf8'));
const cases = config.cases || [];
if (cases.length === 0) {
  console.log('[INFO] cases.json 还没有用例。按真实资源补充后再运行；加 --strict 可让空用例失败。');
  process.exit(strict ? 1 : 0);
}

function request(url, options) {
  return new Promise((resolve, reject) => {
    const target = new URL(url);
    const client = target.protocol === 'https:' ? https : http;
    const req = client.request(
      {
        protocol: target.protocol,
        hostname: target.hostname,
        port: target.port,
        path: target.pathname + target.search,
        method: options.method || 'GET',
        headers: options.headers || {},
        timeout: 10000,
      },
      (res) => {
        let body = '';
        res.on('data', (chunk) => { body += chunk; });
        res.on('end', () => resolve({ status: res.statusCode, body }));
      },
    );
    req.on('timeout', () => req.destroy(new Error('请求超时')));
    req.on('error', reject);
    if (options.body) req.write(options.body);
    req.end();
  });
}

function headersFor(tenant) {
  return {
    Accept: 'application/json',
    'Content-Type': 'application/json',
    'X-Tenant-Id': String(tenant.id),
    ...(tenant.token ? { Authorization: `Bearer ${tenant.token}` } : {}),
    ...(tenant.headers || {}),
  };
}

let failed = 0;
for (const testCase of cases) {
  const url = `${config.baseUrl}${testCase.path}`;
  const body = testCase.body ? JSON.stringify(testCase.body) : undefined;
  const [a, b] = await Promise.all([
    request(url, { method: testCase.method, headers: headersFor(config.tenantA), body }),
    request(url, { method: testCase.method, headers: headersFor(config.tenantB), body }),
  ]);
  const expectA = testCase.expectA || [200];
  const expectB = testCase.expectB || [403, 404];
  const okA = expectA.includes(a.status);
  const okB = expectB.includes(b.status);
  if (!okA || !okB) failed += 1;
  console.log(`${okA && okB ? '[PASS]' : '[FAIL]'} ${testCase.name}: A=${a.status} (期望 ${expectA.join('/')}), B=${b.status} (期望 ${expectB.join('/')})`);
}

if (failed) {
  console.error(`\n[ERROR] ${failed} 个越权用例失败`);
  process.exit(1);
}
console.log(`\n[OK] ${cases.length} 个越权用例通过`);

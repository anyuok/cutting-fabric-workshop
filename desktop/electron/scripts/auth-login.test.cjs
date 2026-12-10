const test = require('node:test');
const assert = require('node:assert/strict');
const http = require('http');
const {
  PLUGIN_ID,
  buildLoginPayload,
  postLogin,
  deleteSession,
  postVerify,
  postRefresh,
  fetchLatestVersion,
  isNewerVersion,
  toBeijingIso,
  refreshDelayMs,
  readAuthBase,
  resolveDeviceType,
} = require('../lib/auth-login.js');

test('desktop login payload forces pluginId and deviceType', () => {
  const built = buildLoginPayload(
    { realm: 'ops', tenantName: ' test ', account: ' admin ', password: '123456' },
    'win32',
  );
  assert.deepEqual(built.body, {
    pluginId: PLUGIN_ID,
    tenantName: 'test',
    account: 'admin',
    password: '123456',
    deviceType: 'windows',
  });
});

test('deviceType maps darwin to macos and other platforms to windows', () => {
  assert.equal(resolveDeviceType('darwin'), 'macos');
  assert.equal(resolveDeviceType('win32'), 'windows');
  assert.equal(resolveDeviceType('linux'), 'windows');
});

test('auth base prefers the environment over the file', () => {
  assert.equal(
    readAuthBase(null, { GARMENT_AUTH_BASE_URL: 'https://erp.example.com' }),
    'https://erp.example.com',
  );
});

test('postLogin sends the fixed body to /api/v1/auth/client/login', async () => {
  let seen = null;
  const server = http.createServer((req, res) => {
    const chunks = [];
    req.on('data', (chunk) => chunks.push(chunk));
    req.on('end', () => {
      seen = { path: req.url, body: JSON.parse(Buffer.concat(chunks).toString('utf8')) };
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ accessToken: 'issued', refreshToken: 'refresh', userId: 'admin' }));
    });
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  try {
    const { port } = server.address();
    const result = await postLogin(`http://127.0.0.1:${port}`, {
      tenantName: 'test',
      account: 'admin',
      password: '123456',
    }, 20000, 'darwin');
    assert.equal(result.ok, true);
    assert.equal(result.body.accessToken, 'issued');
    assert.equal(seen.path, '/api/v1/auth/client/login');
    assert.equal(seen.body.pluginId, PLUGIN_ID);
    assert.equal(seen.body.deviceType, 'macos');
    assert.equal(seen.body.password, '123456');
    assert.equal(seen.body.realm, undefined);
  } finally {
    await new Promise((resolve) => server.close(resolve));
  }
});

test('deleteSession sends bearer auth and pluginId then accepts 204', async () => {
  let seen = null;
  const server = http.createServer((req, res) => {
    const chunks = [];
    req.on('data', (chunk) => chunks.push(chunk));
    req.on('end', () => {
      seen = {
        method: req.method,
        path: req.url,
        authorization: req.headers.authorization,
        idempotencyKey: req.headers['idempotency-key'],
        body: JSON.parse(Buffer.concat(chunks).toString('utf8')),
      };
      res.writeHead(204);
      res.end();
    });
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  try {
    const { port } = server.address();
    const result = await deleteSession(`http://127.0.0.1:${port}`, { accessToken: 'issued-token' });
    assert.equal(result.ok, true);
    assert.equal(result.status, 204);
    assert.equal(seen.method, 'DELETE');
    assert.equal(seen.path, '/api/v1/auth/client/session');
    assert.equal(seen.authorization, 'Bearer issued-token');
    assert.match(String(seen.idempotencyKey || ''), /^[0-9a-f-]{36}$/i);
    assert.deepEqual(seen.body, { pluginId: PLUGIN_ID });
  } finally {
    await new Promise((resolve) => server.close(resolve));
  }
});

test('deleteSession skips the network when accessToken is missing', async () => {
  const result = await deleteSession('http://127.0.0.1:9', {});
  assert.equal(result.ok, true);
  assert.equal(result.skipped, true);
});

test('isNewerVersion compares dotted business versions', () => {
  assert.equal(isNewerVersion('1.0.1', '1.0.0'), true);
  assert.equal(isNewerVersion('1.0.0', '1.0.0'), false);
  assert.equal(isNewerVersion('1.0.0', '1.0.1'), false);
  assert.equal(isNewerVersion('v2.0.0', '1.9.9'), true);
});

test('toBeijingIso converts UTC Z to +08:00', () => {
  assert.equal(toBeijingIso('2026-12-10T03:00:34.192Z'), '2026-12-10T11:00:34.192+08:00');
});

test('refreshDelayMs is 30 seconds before expiresAt', () => {
  const expiresAt = '2026-12-10T11:00:34.192+08:00';
  const now = Date.parse('2026-12-10T10:59:34.192+08:00');
  assert.equal(refreshDelayMs(expiresAt, now), 30 * 1000);
});

test('postRefresh sends pluginId refreshToken and Idempotency-Key', async () => {
  let seen = null;
  const server = http.createServer((req, res) => {
    const chunks = [];
    req.on('data', (chunk) => chunks.push(chunk));
    req.on('end', () => {
      seen = {
        method: req.method,
        path: req.url,
        idempotencyKey: req.headers['idempotency-key'],
        body: JSON.parse(Buffer.concat(chunks).toString('utf8')),
      };
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({
        pluginId: PLUGIN_ID,
        accessToken: 'new-access',
        refreshToken: 'new-refresh',
        expiresAt: '2026-12-10T04:00:00Z',
      }));
    });
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  try {
    const { port } = server.address();
    const result = await postRefresh(
      `http://127.0.0.1:${port}`,
      { refreshToken: 'old-refresh' },
      20000,
      'fixed-idem-key',
    );
    assert.equal(result.ok, true);
    assert.equal(result.body.accessToken, 'new-access');
    assert.equal(seen.method, 'POST');
    assert.equal(seen.path, '/api/v1/auth/client/refresh');
    assert.equal(seen.idempotencyKey, 'fixed-idem-key');
    assert.deepEqual(seen.body, { pluginId: PLUGIN_ID, refreshToken: 'old-refresh' });
  } finally {
    await new Promise((resolve) => server.close(resolve));
  }
});

test('postVerify sends bearer auth and fixed pluginId', async () => {
  let seen = null;
  const server = http.createServer((req, res) => {
    const chunks = [];
    req.on('data', (chunk) => chunks.push(chunk));
    req.on('end', () => {
      seen = {
        method: req.method,
        path: req.url,
        authorization: req.headers.authorization,
        body: JSON.parse(Buffer.concat(chunks).toString('utf8')),
      };
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({
        pluginId: PLUGIN_ID,
        expiresAt: '2026-12-09T03:00:00Z',
      }));
    });
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  try {
    const { port } = server.address();
    const result = await postVerify(`http://127.0.0.1:${port}`, { accessToken: 'issued-token' });
    assert.equal(result.ok, true);
    assert.equal(result.body.expiresAt, '2026-12-09T03:00:00Z');
    assert.equal(seen.method, 'POST');
    assert.equal(seen.path, '/api/v1/auth/client/verify');
    assert.equal(seen.authorization, 'Bearer issued-token');
    assert.deepEqual(seen.body, { pluginId: PLUGIN_ID });
  } finally {
    await new Promise((resolve) => server.close(resolve));
  }
});

test('fetchLatestVersion queries market plugins with deviceType', async () => {
  let seen = null;
  const server = http.createServer((req, res) => {
    seen = { method: req.method, path: req.url };
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({
      pluginId: PLUGIN_ID,
      businessVersion: '1.2.0',
      deviceType: 'windows',
      downloadUrl: 'https://downloads.example.com/setup.exe',
      releasedAt: '2026-12-09T01:00:00Z',
    }));
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  try {
    const { port } = server.address();
    const result = await fetchLatestVersion(`http://127.0.0.1:${port}`, { platform: 'win32' });
    assert.equal(result.ok, true);
    assert.equal(result.body.businessVersion, '1.2.0');
    assert.equal(seen.method, 'GET');
    assert.equal(
      seen.path,
      `/api/v1/market/plugins/${PLUGIN_ID}/latest-version?deviceType=windows`,
    );
  } finally {
    await new Promise((resolve) => server.close(resolve));
  }
});

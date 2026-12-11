const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const {
  buildLoginBody,
  mapLoginError,
  PLUGIN_ID,
  pickPermissionExpiresAt,
  pickAccessExpiresAt,
  isPermissionExpired,
  toBeijingIso,
} = require('../app/login.js');

const appDir = path.join(__dirname, '..', 'app');

test('login body keeps pluginId fixed and trims only the visible account fields', () => {
  const body = buildLoginBody('  test  ', ' admin ', '123456');
  assert.equal(body.pluginId, PLUGIN_ID);
  assert.equal(body.tenantName, 'test');
  assert.equal(body.account, 'admin');
  assert.equal(body.password, '123456');
  assert.equal(['macos', 'windows'].includes(body.deviceType), true);
  assert.equal(body.realm, undefined);
});

test('failed login uses the same fallback copy as the portal', () => {
  assert.deepEqual(mapLoginError({ status: 500, message: '' }), {
    title: '操作失败',
    message: '请稍后重试。',
  });
});

test('permission expiry prefers sessionExpiresAt and converts UTC to Beijing', () => {
  assert.equal(toBeijingIso('2026-12-10T03:00:34.192Z'), '2026-12-10T11:00:34.192+08:00');
  assert.equal(
    pickPermissionExpiresAt({ sessionExpiresAt: '2026-12-17T02:43:22.469Z', expiresAt: '2026-12-10T03:00:34.192Z' }),
    '2026-12-17T10:43:22.469+08:00',
  );
  assert.equal(pickAccessExpiresAt({ expiresAt: '2026-12-10T03:00:34.192Z' }), '2026-12-10T11:00:34.192+08:00');
  assert.equal(isPermissionExpired('2026-12-09T03:00:00Z', Date.parse('2026-12-09T03:00:01Z')), true);
  assert.equal(isPermissionExpired('2026-12-09T03:00:00Z', Date.parse('2026-12-09T02:59:59Z')), false);
  assert.equal(isPermissionExpired('', Date.now()), false);
});

test('workbench title drops the local-workbench label and uses the jomall logo', () => {
  const html = fs.readFileSync(path.join(appDir, 'index.html'), 'utf8');
  assert.equal(html.includes('本地工作台'), false);
  assert.match(html, /<title>裁片工坊<\/title>/);
  assert.match(html, /src="\/app\/jomall-logo\.png"/);
  assert.match(html, /sessionStorage\.getItem\("jomall_bearer_token"\)/);
  assert.match(html, /garmentDesktop\.checkForUpdate/);
  assert.match(html, /startPermissionWatch/);
  assert.equal(html.includes('setInterval'), false);
  const loginJs = fs.readFileSync(path.join(appDir, 'login.js'), 'utf8');
  assert.equal(/addEventListener\(\s*['"]focus['"]/.test(loginJs), false);
  assert.match(loginJs, /RESUME_COOLDOWN_MS/);
});

test('login page names the workshop and posts the portal fields', () => {
  const html = fs.readFileSync(path.join(appDir, 'login.html'), 'utf8');
  const config = JSON.parse(fs.readFileSync(path.join(appDir, 'auth-config.json'), 'utf8'));
  assert.match(html, /JOMALL 裁片工坊/);
  assert.equal(html.includes('JOMALL 应用市场'), false);
  assert.match(html, /src="\/app\/jomall-logo\.png"/);
  assert.equal(config.baseUrl, 'https://app.jomalls.com');
});

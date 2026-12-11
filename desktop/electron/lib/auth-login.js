'use strict';

const crypto = require('crypto');
const fs = require('fs');
const http = require('http');
const https = require('https');
const { URL } = require('url');

const DEFAULT_AUTH_BASE = 'https://app.jomalls.com';
const PLUGIN_ID = 'cutting-fabric-workshop';
const MAX_FIELD = 200;
const LOGIN_PATH = '/api/v1/auth/client/login';
const SESSION_PATH = '/api/v1/auth/client/session';
const VERIFY_PATH = '/api/v1/auth/client/verify';
const REFRESH_PATH = '/api/v1/auth/client/refresh';
const REFRESH_BEFORE_MS = 30 * 1000;

function latestVersionPath(pluginId, deviceType) {
  const id = encodeURIComponent(String(pluginId));
  const device = encodeURIComponent(String(deviceType));
  return `/api/v1/market/plugins/${id}/latest-version?deviceType=${device}`;
}

function normalizeAuthBase(value) {
  const url = new URL(String(value || '').trim());
  if (url.protocol !== 'http:' && url.protocol !== 'https:') {
    throw new Error('授权服务地址必须是 http 或 https');
  }
  if (url.username || url.password || url.search || url.hash || (url.pathname && url.pathname !== '/')) {
    throw new Error('授权服务地址只保留协议和主机');
  }
  return url.origin;
}

function readAuthBase(configPath, env) {
  const source = env || process.env;
  const fromEnv = source.GARMENT_AUTH_BASE_URL && String(source.GARMENT_AUTH_BASE_URL).trim();
  if (fromEnv) return normalizeAuthBase(fromEnv);
  if (configPath && fs.existsSync(configPath)) {
    try {
      const data = JSON.parse(fs.readFileSync(configPath, 'utf8'));
      if (data && data.baseUrl) return normalizeAuthBase(data.baseUrl);
    } catch (error) {
      if (error && error.code === 'ENOENT') return DEFAULT_AUTH_BASE;
      if (error instanceof SyntaxError) return DEFAULT_AUTH_BASE;
      throw error;
    }
  }
  return DEFAULT_AUTH_BASE;
}

function resolveDeviceType(platform) {
  const value = platform == null ? process.platform : String(platform);
  return value === 'darwin' ? 'macos' : 'windows';
}

function newIdempotencyKey() {
  return crypto.randomUUID();
}

function buildLoginPayload(data, platform) {
  const source = data && typeof data === 'object' ? data : {};
  const tenantName = String(source.tenantName || '').trim();
  const account = String(source.account || '').trim();
  const password = source.password == null ? '' : String(source.password);
  if (!tenantName || !account || !password) {
    return { error: { status: 400, body: { code: 'VALIDATION_FAILED', message: '请填写租户名称、账号和密码' } } };
  }
  if (Math.max(tenantName.length, account.length, password.length) > MAX_FIELD) {
    return { error: { status: 400, body: { code: 'VALIDATION_FAILED', message: '登录请求无效' } } };
  }
  return {
    body: {
      pluginId: PLUGIN_ID,
      tenantName,
      account,
      password,
      deviceType: resolveDeviceType(platform),
    },
  };
}

function requestJson(method, target, options = {}) {
  const {
    bodyObject = null,
    headers = {},
    timeoutMs = 20000,
    allowEmptyBody = false,
  } = options;
  const payload = bodyObject == null ? null : Buffer.from(JSON.stringify(bodyObject), 'utf8');
  const lib = target.protocol === 'https:' ? https : http;
  const reqHeaders = {
    Accept: 'application/json',
    ...headers,
  };
  if (payload) {
    reqHeaders['Content-Type'] = 'application/json';
    reqHeaders['Content-Length'] = payload.length;
  }
  return new Promise((resolve) => {
    const req = lib.request({
      protocol: target.protocol,
      hostname: target.hostname,
      port: target.port || (target.protocol === 'https:' ? 443 : 80),
      path: target.pathname + (target.search || ''),
      method,
      headers: reqHeaders,
      timeout: timeoutMs,
    }, (res) => {
      const chunks = [];
      let size = 0;
      res.on('data', (chunk) => {
        size += chunk.length;
        if (size > 1_000_000) {
          req.destroy();
          resolve({ ok: false, status: 0, body: { code: 'UPSTREAM_UNAVAILABLE', message: '请稍后重试。' } });
          return;
        }
        chunks.push(chunk);
      });
      res.on('end', () => {
        const text = Buffer.concat(chunks).toString('utf8');
        let body = {};
        if (text) {
          try {
            body = JSON.parse(text);
          } catch {
            body = allowEmptyBody ? {} : { message: '请稍后重试。' };
          }
        }
        const status = res.statusCode || 0;
        resolve({ ok: status >= 200 && status < 300, status, body });
      });
    });
    req.on('timeout', () => {
      req.destroy();
      resolve({ ok: false, status: 0, body: { code: 'UPSTREAM_UNAVAILABLE', message: '请稍后重试。' } });
    });
    req.on('error', () => {
      resolve({ ok: false, status: 0, body: { code: 'UPSTREAM_UNAVAILABLE', message: '请稍后重试。' } });
    });
    if (payload) req.write(payload);
    req.end();
  });
}

function postLogin(baseUrl, data, timeoutMs = 20000, platform) {
  const built = buildLoginPayload(data, platform);
  if (built.error) return Promise.resolve({ ok: false, status: built.error.status, body: built.error.body });
  let target;
  try {
    target = new URL(`${normalizeAuthBase(baseUrl)}${LOGIN_PATH}`);
  } catch {
    return Promise.resolve({ ok: false, status: 0, body: { code: 'UPSTREAM_UNAVAILABLE', message: '请稍后重试。' } });
  }
  return requestJson('POST', target, { bodyObject: built.body, timeoutMs });
}

function deleteSession(baseUrl, data, timeoutMs = 5000) {
  const accessToken = data && data.accessToken != null ? String(data.accessToken).trim() : '';
  if (!accessToken) {
    return Promise.resolve({ ok: true, status: 0, body: {}, skipped: true });
  }
  let target;
  try {
    target = new URL(`${normalizeAuthBase(baseUrl)}${SESSION_PATH}`);
  } catch {
    return Promise.resolve({ ok: false, status: 0, body: { code: 'UPSTREAM_UNAVAILABLE', message: '请稍后重试。' } });
  }
  return requestJson('DELETE', target, {
    bodyObject: { pluginId: PLUGIN_ID },
    headers: {
      Authorization: `Bearer ${accessToken}`,
      'Idempotency-Key': newIdempotencyKey(),
    },
    timeoutMs,
    allowEmptyBody: true,
  });
}

function postVerify(baseUrl, data, timeoutMs = 15000) {
  const accessToken = data && data.accessToken != null ? String(data.accessToken).trim() : '';
  if (!accessToken) {
    return Promise.resolve({
      ok: false,
      status: 401,
      body: { code: 'SESSION_EXPIRED', message: '平台会话已失效，请重新登录。' },
    });
  }
  let target;
  try {
    target = new URL(`${normalizeAuthBase(baseUrl)}${VERIFY_PATH}`);
  } catch {
    return Promise.resolve({ ok: false, status: 0, body: { code: 'UPSTREAM_UNAVAILABLE', message: '请稍后重试。' } });
  }
  return requestJson('POST', target, {
    bodyObject: { pluginId: PLUGIN_ID },
    headers: {
      Authorization: `Bearer ${accessToken}`,
    },
    timeoutMs,
  });
}

function postRefresh(baseUrl, data, timeoutMs = 20000, idempotencyKey) {
  const refreshToken = data && data.refreshToken != null ? String(data.refreshToken).trim() : '';
  if (!refreshToken) {
    return Promise.resolve({
      ok: false,
      status: 401,
      body: { code: 'SESSION_EXPIRED', message: '平台会话已失效，请重新登录。' },
    });
  }
  let target;
  try {
    target = new URL(`${normalizeAuthBase(baseUrl)}${REFRESH_PATH}`);
  } catch {
    return Promise.resolve({ ok: false, status: 0, body: { code: 'UPSTREAM_UNAVAILABLE', message: '请稍后重试。' } });
  }
  const key = idempotencyKey || newIdempotencyKey();
  return requestJson('POST', target, {
    bodyObject: { pluginId: PLUGIN_ID, refreshToken },
    headers: {
      'Idempotency-Key': key,
    },
    timeoutMs,
  }).then((result) => {
    result.idempotencyKey = key;
    return result;
  });
}

function pad2(n) {
  return String(n).padStart(2, '0');
}

/** Convert an API UTC/offset timestamp to explicit Beijing time (+08:00). */
function toBeijingIso(value) {
  const raw = String(value || '').trim();
  if (!raw) return '';
  const ms = Date.parse(raw);
  if (!Number.isFinite(ms)) return '';
  const bj = new Date(ms + 8 * 60 * 60 * 1000);
  const yyyy = bj.getUTCFullYear();
  const mm = pad2(bj.getUTCMonth() + 1);
  const dd = pad2(bj.getUTCDate());
  const hh = pad2(bj.getUTCHours());
  const mi = pad2(bj.getUTCMinutes());
  const ss = pad2(bj.getUTCSeconds());
  const mss = String(bj.getUTCMilliseconds()).padStart(3, '0');
  return `${yyyy}-${mm}-${dd}T${hh}:${mi}:${ss}.${mss}+08:00`;
}

function refreshDelayMs(expiresAt, nowMs = Date.now()) {
  const end = Date.parse(String(expiresAt || '').trim());
  if (!Number.isFinite(end)) return null;
  return end - nowMs - REFRESH_BEFORE_MS;
}

function parseVersionParts(value) {
  return String(value || '')
    .trim()
    .replace(/^v/i, '')
    .split(/[.+-]/)
    .filter((part) => part.length > 0)
    .map((part) => {
      const n = Number.parseInt(part, 10);
      return Number.isFinite(n) ? n : 0;
    });
}

function isNewerVersion(remoteVersion, localVersion) {
  const remote = parseVersionParts(remoteVersion);
  const local = parseVersionParts(localVersion);
  const length = Math.max(remote.length, local.length);
  for (let i = 0; i < length; i += 1) {
    const left = remote[i] || 0;
    const right = local[i] || 0;
    if (left > right) return true;
    if (left < right) return false;
  }
  return false;
}

function fetchLatestVersion(baseUrl, options = {}, timeoutMs = 15000) {
  const deviceType = resolveDeviceType(options.platform);
  const pluginId = options.pluginId == null ? PLUGIN_ID : options.pluginId;
  let target;
  try {
    target = new URL(`${normalizeAuthBase(baseUrl)}${latestVersionPath(pluginId, deviceType)}`);
  } catch {
    return Promise.resolve({ ok: false, status: 0, body: { code: 'UPSTREAM_UNAVAILABLE', message: '请稍后重试。' } });
  }
  return requestJson('GET', target, { timeoutMs });
}

module.exports = {
  DEFAULT_AUTH_BASE,
  PLUGIN_ID,
  LOGIN_PATH,
  SESSION_PATH,
  VERIFY_PATH,
  REFRESH_PATH,
  REFRESH_BEFORE_MS,
  normalizeAuthBase,
  readAuthBase,
  resolveDeviceType,
  newIdempotencyKey,
  buildLoginPayload,
  postLogin,
  deleteSession,
  postVerify,
  postRefresh,
  toBeijingIso,
  refreshDelayMs,
  latestVersionPath,
  parseVersionParts,
  isNewerVersion,
  fetchLatestVersion,
};

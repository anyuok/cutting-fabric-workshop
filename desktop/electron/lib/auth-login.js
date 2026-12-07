'use strict';

const fs = require('fs');
const http = require('http');
const https = require('https');
const { URL } = require('url');

const DEFAULT_AUTH_BASE = 'http://8.148.10.32';
const MAX_FIELD = 200;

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

function buildLoginPayload(data) {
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
  return { body: { realm: 'tenant', tenantName, account, password } };
}

function postLogin(baseUrl, data, timeoutMs = 20000) {
  const built = buildLoginPayload(data);
  if (built.error) return Promise.resolve({ ok: false, status: built.error.status, body: built.error.body });
  let target;
  try {
    target = new URL(`${normalizeAuthBase(baseUrl)}/auth/login`);
  } catch {
    return Promise.resolve({ ok: false, status: 0, body: { code: 'UPSTREAM_UNAVAILABLE', message: '请稍后重试。' } });
  }
  const payload = Buffer.from(JSON.stringify(built.body), 'utf8');
  const lib = target.protocol === 'https:' ? https : http;
  return new Promise((resolve) => {
    const req = lib.request({
      protocol: target.protocol,
      hostname: target.hostname,
      port: target.port || (target.protocol === 'https:' ? 443 : 80),
      path: target.pathname,
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
        'Content-Length': payload.length,
      },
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
        try {
          body = text ? JSON.parse(text) : {};
        } catch {
          body = { message: '请稍后重试。' };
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
    req.write(payload);
    req.end();
  });
}

module.exports = {
  DEFAULT_AUTH_BASE,
  normalizeAuthBase,
  readAuthBase,
  buildLoginPayload,
  postLogin,
};

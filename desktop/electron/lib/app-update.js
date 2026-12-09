'use strict';

const fs = require('fs');
const http = require('http');
const https = require('https');
const path = require('path');
const { URL } = require('url');
const { spawn } = require('child_process');

function installerFileName(downloadUrl, fallbackVersion) {
  try {
    const pathname = new URL(String(downloadUrl || '')).pathname || '';
    const raw = path.basename(pathname);
    const base = raw ? decodeURIComponent(raw) : '';
    if (base && base !== '/' && base !== '.') return base;
  } catch {
    /* fall through */
  }
  const version = String(fallbackVersion || 'update').replace(/[^\w.-]+/g, '_');
  return process.platform === 'darwin' ? `JOMALL-update-${version}.dmg` : `JOMALL-update-${version}.exe`;
}

function downloadInstaller(downloadUrl, destPath, options = {}) {
  const timeoutMs = options.timeoutMs == null ? 10 * 60 * 1000 : options.timeoutMs;
  const onProgress = typeof options.onProgress === 'function' ? options.onProgress : null;
  const maxRedirects = 10;

  return new Promise((resolve, reject) => {
    let settled = false;
    const fail = (error) => {
      if (settled) return;
      settled = true;
      fs.unlink(destPath, () => reject(error));
    };
    const succeed = () => {
      if (settled) return;
      settled = true;
      resolve(destPath);
    };

    const follow = (currentUrl, redirectsLeft) => {
      let target;
      try {
        target = new URL(currentUrl);
      } catch (error) {
        fail(error);
        return;
      }
      if (target.protocol !== 'http:' && target.protocol !== 'https:') {
        fail(new Error('下载地址必须是 http 或 https'));
        return;
      }
      const lib = target.protocol === 'https:' ? https : http;
      const req = lib.request({
        protocol: target.protocol,
        hostname: target.hostname,
        port: target.port || (target.protocol === 'https:' ? 443 : 80),
        path: target.pathname + (target.search || ''),
        method: 'GET',
        timeout: timeoutMs,
        headers: { Accept: '*/*' },
      }, (res) => {
        const status = res.statusCode || 0;
        if ([301, 302, 303, 307, 308].includes(status) && res.headers.location) {
          res.resume();
          if (redirectsLeft <= 0) {
            fail(new Error('下载重定向过多'));
            return;
          }
          follow(new URL(res.headers.location, target).href, redirectsLeft - 1);
          return;
        }
        if (status !== 200) {
          res.resume();
          fail(new Error(`下载失败（HTTP ${status}）`));
          return;
        }
        const total = Number(res.headers['content-length']) || 0;
        let received = 0;
        const file = fs.createWriteStream(destPath);
        res.on('data', (chunk) => {
          received += chunk.length;
          if (total > 0 && onProgress) onProgress(Math.min(1, received / total));
        });
        res.pipe(file);
        file.on('finish', () => {
          file.close((error) => {
            if (error) fail(error);
            else succeed();
          });
        });
        file.on('error', fail);
        res.on('error', fail);
      });
      req.on('timeout', () => {
        req.destroy();
        fail(new Error('下载超时'));
      });
      req.on('error', fail);
      req.end();
    };

    follow(String(downloadUrl || ''), maxRedirects);
  });
}

function launchInstaller(installerPath) {
  const file = path.resolve(String(installerPath || ''));
  if (!file || !fs.existsSync(file)) {
    throw new Error('安装包不存在');
  }
  if (process.platform === 'win32') {
    const child = spawn(file, [], {
      detached: true,
      stdio: 'ignore',
      windowsHide: false,
    });
    child.unref();
    return;
  }
  const child = spawn('open', [file], {
    detached: true,
    stdio: 'ignore',
  });
  child.unref();
}

module.exports = {
  installerFileName,
  downloadInstaller,
  launchInstaller,
};

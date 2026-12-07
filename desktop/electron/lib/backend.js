'use strict';

const { spawn } = require('child_process');
const http = require('http');
const path = require('path');
const {
  resolveWorkshopRoots,
  resolvePythonExecutable,
  resolveBackendCommand,
  assertWorkshopPresent,
} = require('./paths');
const { findFreePort } = require('./ports');

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function getBody(port, urlPath, timeoutMs = 1500) {
  return new Promise((resolve) => {
    const req = http.get(
      {
        host: '127.0.0.1',
        port,
        path: urlPath,
        timeout: timeoutMs,
        family: 4,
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
    req.on('timeout', () => {
      req.destroy();
      resolve(null);
    });
    req.on('error', () => resolve(null));
  });
}

async function probeLocal(port, timeoutMs = 1500) {
  const health = await getBody(port, '/api/health', timeoutMs);
  if (!health || health.status < 200 || health.status >= 300) return false;
  try {
    const json = JSON.parse(health.body);
    return json && json.ok === true && json.local === true;
  } catch {
    return false;
  }
}

async function waitUntilReady(port, { timeoutMs = 60000, intervalMs = 400 } = {}) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    // eslint-disable-next-line no-await-in-loop
    if (await probeLocal(port)) return true;
    // eslint-disable-next-line no-await-in-loop
    await sleep(intervalMs);
  }
  return false;
}

function buildSpawnArgs(roots, port, pythonExe) {
  const backendExe = resolveBackendCommand(roots);
  if (backendExe) {
    return {
      command: backendExe,
      args: ['--no-browser', '--port', String(port)],
      cwd: path.dirname(backendExe),
      via: 'bundled-exe',
    };
  }
  if (process.platform === 'win32' && pythonExe === 'py') {
    return {
      command: 'py',
      args: ['-3', roots.launchPy, '--no-browser', '--port', String(port)],
      cwd: roots.serviceRoot,
      via: 'python-source',
    };
  }
  return {
    command: pythonExe,
    args: [roots.launchPy, '--no-browser', '--port', String(port)],
    cwd: roots.serviceRoot,
    via: 'python-source',
  };
}

function runTaskKill(pid) {
  return new Promise((resolve) => {
    const child = spawn('taskkill', ['/pid', String(pid), '/T', '/F'], {
      stdio: 'ignore',
      windowsHide: true,
    });
    child.on('exit', () => resolve());
    child.on('error', () => resolve());
  });
}

async function killProcessTree(child) {
  if (!child || !child.pid) return;
  if (process.platform === 'win32') {
    await runTaskKill(child.pid);
    return;
  }
  try {
    process.kill(-child.pid, 'SIGTERM');
  } catch {
    try {
      child.kill('SIGTERM');
    } catch {
      /* ignore */
    }
  }
}

async function waitUntilStopped(port, { timeoutMs = 10000, intervalMs = 150 } = {}) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    // eslint-disable-next-line no-await-in-loop
    if (!(await probeLocal(port, 400))) return true;
    // eslint-disable-next-line no-await-in-loop
    await sleep(intervalMs);
  }
  return !(await probeLocal(port, 400));
}

async function startLocalBackend(options = {}) {
  const roots = resolveWorkshopRoots();
  assertWorkshopPresent(roots);
  const port = options.port || (await findFreePort(8765));
  const pythonExe = resolvePythonExecutable();
  const spawnSpec = buildSpawnArgs(roots, port, pythonExe);
  const child = spawn(spawnSpec.command, spawnSpec.args, {
    cwd: spawnSpec.cwd,
    env: { ...process.env, ...(options.env || {}) },
    stdio: ['ignore', 'pipe', 'pipe'],
    windowsHide: true,
    detached: process.platform !== 'win32',
  });

  const logs = [];
  const pushLog = (buf) => {
    const text = buf.toString('utf8');
    logs.push(text);
    if (logs.length > 40) logs.shift();
  };
  child.stdout.on('data', pushLog);
  child.stderr.on('data', pushLog);

  let exitCode = null;
  child.on('exit', (code) => {
    exitCode = code;
  });

  const ready = await waitUntilReady(port, {
    timeoutMs: options.timeoutMs || 90000,
  });
  if (!ready) {
    await killProcessTree(child);
    const tail = logs.join('').slice(-2000);
    throw new Error(
      `本机服务未在端口 ${port} 就绪（exit=${exitCode}）。日志尾部：\n${tail}`,
    );
  }

  return {
    port,
    baseUrl: `http://127.0.0.1:${port}/`,
    child,
    roots,
    via: spawnSpec.via,
    async stop() {
      await killProcessTree(child);
      await waitUntilStopped(port);
    },
  };
}

module.exports = {
  startLocalBackend,
  waitUntilReady,
  probeLocal,
  killProcessTree,
};

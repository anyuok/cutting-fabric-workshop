'use strict';

const { spawn } = require('child_process');
const crypto = require('crypto');
const fs = require('fs');
const fsp = require('fs').promises;
const path = require('path');
const {
  resolveWorkshopRoots,
  resolvePythonExecutable,
  resolveBackendCommand,
  assertWorkshopPresent,
} = require('./paths');
const { killProcessTree } = require('./backend');

function electronDialog() {
  // Soft require so Node unit tests can load scan helpers without Electron.
  // eslint-disable-next-line global-require, import/no-extraneous-dependencies
  return require('electron').dialog;
}

const OUTPUT_DIR_SUFFIX = '工具制作';
/** @deprecated use OUTPUT_DIR_SUFFIX / outputDirNameForSource */
const OUTPUT_DIR_NAME = OUTPUT_DIR_SUFFIX;
const DEFAULT_TIMEOUT_MS = 10 * 60 * 1000;
const CONCURRENCY = 1;

function nowIso() {
  return new Date().toISOString();
}

function isPsdName(name) {
  return /\.psd$/i.test(name);
}

function normalizeRel(rel) {
  return String(rel || '').replace(/\\/g, '/');
}

/** Sibling output folder: 「未制作」→「未制作工具制作」. */
function outputDirNameForSource(sourceRootOrName) {
  const base = path.basename(String(sourceRootOrName || ''));
  if (!base || base === '.' || base === '..') {
    throw new Error('拒绝：无效的源文件夹名');
  }
  return `${base}${OUTPUT_DIR_SUFFIX}`;
}

function isOutputDirName(name) {
  const n = String(name || '');
  return n === OUTPUT_DIR_SUFFIX || n.endsWith(OUTPUT_DIR_SUFFIX);
}

function safeRelativeInside(root, candidateRel) {
  const absolute = assertPathInside(root, path.join(root, candidateRel || ''));
  const rel = normalizeRel(path.relative(root, absolute));
  if (!rel || rel === '.' || path.isAbsolute(rel) || rel.split('/').includes('..')) {
    throw new Error('拒绝：非法相对路径');
  }
  return { absolute, relative: rel };
}

async function walkPsdFiles(rootDir) {
  const root = path.resolve(rootDir);
  const files = [];
  let ignored = 0;

  async function walk(dir, relParts) {
    let entries;
    try {
      entries = await fsp.readdir(dir, { withFileTypes: true });
    } catch {
      return;
    }
    for (const entry of entries) {
      if (isOutputDirName(entry.name)) {
        ignored += 1;
        continue;
      }
      const abs = path.join(dir, entry.name);
      const nextRel = relParts.concat(entry.name);
      if (entry.isDirectory()) {
        // eslint-disable-next-line no-await-in-loop
        await walk(abs, nextRel);
        continue;
      }
      if (!entry.isFile()) {
        ignored += 1;
        continue;
      }
      if (!isPsdName(entry.name)) {
        ignored += 1;
        continue;
      }
      // eslint-disable-next-line no-await-in-loop
      const st = await fsp.stat(abs);
      files.push({
        absolute: abs,
        relative: normalizeRel(nextRel.join('/')),
        bytes: st.size,
      });
    }
  }

  await walk(root, []);
  files.sort((a, b) => a.relative.localeCompare(b.relative, 'zh'));
  return { root, files, ignored };
}

function assertPathInside(root, candidate) {
  const resolvedRoot = path.resolve(root);
  const resolved = path.resolve(candidate);
  const rel = path.relative(resolvedRoot, resolved);
  if (rel.startsWith('..') || path.isAbsolute(rel)) {
    throw new Error('路径越界：拒绝访问所选目录之外的路径');
  }
  return resolved;
}

function buildWorkerSpawn(roots, pythonExe) {
  const backendExe = resolveBackendCommand(roots);
  if (backendExe) {
    return {
      command: backendExe,
      argsPrefix: ['--batch-cut'],
      cwd: path.dirname(backendExe),
      via: 'bundled-exe',
    };
  }
  if (process.platform === 'win32' && pythonExe === 'py') {
    return {
      command: 'py',
      argsPrefix: ['-3', roots.launchPy, '--batch-cut'],
      cwd: roots.serviceRoot,
      via: 'python-source',
    };
  }
  return {
    command: pythonExe,
    argsPrefix: [roots.launchPy, '--batch-cut'],
    cwd: roots.serviceRoot,
    via: 'python-source',
  };
}

function normalizeIdentity(source) {
  const src = source && typeof source === 'object' ? source : {};
  return {
    tenantId: src.tenantId != null && String(src.tenantId).trim() !== '' ? String(src.tenantId).trim() : '',
    userId: src.userId != null ? String(src.userId).trim() : '',
    tenantName: src.tenantName != null ? String(src.tenantName).trim() : '',
    account: src.account != null ? String(src.account).trim() : '',
  };
}

function identitiesMatch(left, right) {
  const a = normalizeIdentity(left);
  const b = normalizeIdentity(right);
  if (a.tenantId && a.userId && b.tenantId && b.userId) {
    return a.tenantId === b.tenantId && a.userId === b.userId;
  }
  if (a.tenantName && a.account && b.tenantName && b.account) {
    return a.tenantName.toLowerCase() === b.tenantName.toLowerCase()
      && a.account.toLowerCase() === b.account.toLowerCase();
  }
  return false;
}

function createBatchManager({ getMainWindow } = {}) {
  const batches = new Map();
  let activeChild = null;
  let stoppingAll = false;
  let pausingAll = false;
  let ownerIdentity = null;
  let queue = Promise.resolve();

  function snapshot() {
    const list = [...batches.values()].map((batch) => ({
      id: batch.id,
      name: batch.name,
      sourceRoot: batch.sourceRoot,
      outputRoot: batch.outputRoot,
      createdAt: batch.createdAt,
      status: batch.status,
      ended: batch.ended,
      total: batch.files.length,
      saved: batch.files.filter((f) => f.state === 'saved').length,
      cutFailed: batch.files.filter((f) => f.state === 'cut_failed').length,
      saveFailed: batch.files.filter((f) => f.state === 'save_failed').length,
      remaining: batch.files.filter((f) => !['saved', 'cut_failed', 'save_failed'].includes(f.state)).length,
      files: batch.files.map((f) => ({
        relative: f.relative,
        bytes: f.bytes,
        state: f.state,
        stage: f.stage,
        detail: f.detail,
        output: f.output,
        error: f.error,
        endedAt: f.endedAt,
      })),
    }));
    list.sort((a, b) => (a.createdAt < b.createdAt ? 1 : -1));
    return {
      batches: list,
      activeBatchId: list.find((b) => b.status === 'running')?.id
        || list.find((b) => b.status === 'paused')?.id
        || list[0]?.id
        || null,
      stoppingAll,
      pausingAll,
      hasPaused: list.some((b) => b.status === 'paused' && !b.ended),
      concurrency: CONCURRENCY,
    };
  }

  function requeueInterrupted(batch, detail) {
    const message = detail || '登录失效已暂停';
    for (const file of batch.files) {
      if (file.state === 'processing') {
        file.state = 'queued';
        file.stage = null;
        file.detail = message;
        file.error = null;
        delete file.endedAt;
      } else if (file.state === 'queued') {
        file.detail = message;
      }
    }
  }

  function markBatchPaused(batch) {
    requeueInterrupted(batch, '登录失效已暂停');
    batch.pauseRequested = true;
    batch.cancelRequested = false;
    batch.ended = false;
    batch.status = 'paused';
    batch.finishedAt = null;
  }

  function shouldPause(batch) {
    return pausingAll || (batch && batch.pauseRequested);
  }

  function emitUpdate() {
    const win = typeof getMainWindow === 'function' ? getMainWindow() : null;
    if (win && !win.isDestroyed()) {
      win.webContents.send('batch:updated', snapshot());
    }
  }

  async function pickDirectory(browserWindow) {
    const parent = browserWindow && !browserWindow.isDestroyed() ? browserWindow : undefined;
    const result = await electronDialog().showOpenDialog(parent, {
      title: '选择含 PSD 的文件夹',
      properties: ['openDirectory'],
    });
    if (result.canceled || !result.filePaths[0]) {
      return { canceled: true };
    }
    const root = result.filePaths[0];
    const base = path.basename(root);
    if (isOutputDirName(base)) {
      return {
        canceled: false,
        error: '请选择原件所在的文件夹。名称以「工具制作」结尾的目录用于存放结果。',
        name: base,
        files: [],
        ignored: 0,
      };
    }
    const scanned = await walkPsdFiles(root);
    const outputName = outputDirNameForSource(scanned.root);
    return {
      canceled: false,
      name: base,
      root: scanned.root,
      files: scanned.files.map((f) => ({ relative: f.relative, bytes: f.bytes })),
      ignored: scanned.ignored,
      outputRoot: path.join(path.dirname(scanned.root), outputName),
      outputName,
    };
  }

  function runWorker(file, batch) {
    return new Promise((resolve) => {
      const roots = resolveWorkshopRoots();
      assertWorkshopPresent(roots);
      const pythonExe = resolvePythonExecutable();
      const spec = buildWorkerSpawn(roots, pythonExe);
      const sourceAbs = assertPathInside(batch.sourceRoot, file.absolute);
      const outputRoot = path.resolve(batch.outputRoot);
      // output root is sibling of source root — allow only under that tree
      const relOut = path.relative(path.dirname(batch.sourceRoot), outputRoot);
      if (relOut.startsWith('..') || path.isAbsolute(relOut)) {
        file.state = 'save_failed';
        file.error = '输出目录不合法';
        file.endedAt = nowIso();
        resolve();
        return;
      }

      const args = spec.argsPrefix.concat([
        '--source',
        sourceAbs,
        '--output-root',
        outputRoot,
        '--relative',
        file.relative,
      ]);
      file.state = 'processing';
      file.stage = 'reading';
      file.detail = '读取 PSD';
      emitUpdate();

      const child = spawn(spec.command, args, {
        cwd: spec.cwd,
        env: {
          ...process.env,
          PYTHONIOENCODING: 'utf-8',
          PYTHONUTF8: '1',
        },
        stdio: ['ignore', 'pipe', 'pipe'],
        windowsHide: true,
      });
      activeChild = child;
      let stdout = '';
      let stderr = '';
      const timer = setTimeout(() => {
        file.error = `处理超时（>${DEFAULT_TIMEOUT_MS}ms）`;
        killProcessTree(child).catch(() => {});
      }, DEFAULT_TIMEOUT_MS);

      child.stdout.on('data', (buf) => {
        stdout += buf.toString('utf8');
        const lines = stdout.split(/\r?\n/);
        stdout = lines.pop() || '';
        for (const line of lines) {
          if (!line.trim()) continue;
          try {
            const evt = JSON.parse(line);
            if (evt.type === 'stage') {
              file.stage = evt.stage;
              const labels = {
                reading: '读取 PSD',
                extracting: '提取裁片',
                writing: '写入 PSD',
                verifying: '验证输出',
              };
              file.detail = labels[evt.stage] || evt.stage;
              emitUpdate();
            } else if (evt.type === 'result' && evt.ok) {
              file.state = 'saved';
              file.output = evt.output;
              file.detail = `${path.basename(batch.outputRoot)}/${normalizeRel(evt.relative)}`;
              file.regionCount = evt.region_count;
              file.sourceSha256 = evt.source_sha256;
            } else if (evt.type === 'error') {
              file.state = 'cut_failed';
              file.error = evt.error || '裁片失败';
              file.detail = file.error;
            }
          } catch {
            /* ignore non-json */
          }
        }
      });
      child.stderr.on('data', (buf) => {
        stderr += buf.toString('utf8');
        if (stderr.length > 4000) stderr = stderr.slice(-4000);
      });
      child.on('error', (err) => {
        clearTimeout(timer);
        activeChild = null;
        if (shouldPause(batch)) {
          if (file.state !== 'saved') {
            file.state = 'queued';
            file.stage = null;
            file.detail = '登录失效已暂停';
            file.error = null;
            delete file.endedAt;
          }
        } else if (file.state === 'processing') {
          file.state = 'cut_failed';
          file.error = err.message;
          file.detail = err.message;
        }
        emitUpdate();
        resolve();
      });
      child.on('exit', async (code) => {
        clearTimeout(timer);
        activeChild = null;
        // Drain leftover stdout
        if (stdout.trim()) {
          try {
            const evt = JSON.parse(stdout.trim());
            if (evt.type === 'result' && evt.ok) {
              file.state = 'saved';
              file.output = evt.output;
              file.detail = `${path.basename(batch.outputRoot)}/${normalizeRel(evt.relative)}`;
            } else if (evt.type === 'error') {
              file.state = 'cut_failed';
              file.error = evt.error;
              file.detail = evt.error;
            }
          } catch {
            /* ignore */
          }
        }
        if (shouldPause(batch) && file.state !== 'saved') {
          // Auth-loss pause: do not fail the in-flight file; keep it retryable.
          file.state = 'queued';
          file.stage = null;
          file.detail = '登录失效已暂停';
          file.error = null;
          delete file.endedAt;
        } else if (file.state === 'processing') {
          // Exit 0 without a parsed result is not success (encoding/truncated stdout).
          file.state = 'cut_failed';
          file.error =
            file.error ||
            (code === 0
              ? '子进程未返回可解析的成功结果'
              : `子进程退出码 ${code}${stderr ? `：${stderr.slice(-500)}` : ''}`);
          file.detail = file.error;
        }
        // Best-effort cleanup of orphan temps for this relative path
        try {
          const destDir = path.join(batch.outputRoot, path.dirname(file.relative));
          const entries = await fsp.readdir(destDir).catch(() => []);
          await Promise.all(
            entries
              .filter((name) => name.startsWith('.batch-cut-') && name.endsWith('.psd.tmp'))
              .map((name) => fsp.unlink(path.join(destDir, name)).catch(() => {})),
          );
        } catch {
          /* ignore */
        }
        file.endedAt = nowIso();
        emitUpdate();
        resolve();
      });
    });
  }

  async function processBatch(batch) {
    if (stoppingAll || batch.cancelRequested) {
      batch.ended = true;
      batch.status = 'stopped';
      batch.finishedAt = nowIso();
      emitUpdate();
      return;
    }
    if (shouldPause(batch)) {
      markBatchPaused(batch);
      emitUpdate();
      return;
    }
    batch.status = 'running';
    batch.pauseRequested = false;
    emitUpdate();
    for (const file of batch.files) {
      if (stoppingAll || batch.cancelRequested || shouldPause(batch)) break;
      if (file.state !== 'queued') continue;
      // eslint-disable-next-line no-await-in-loop
      await runWorker(file, batch);
      // Ensure previous child fully cleared before next
      // eslint-disable-next-line no-await-in-loop
      while (activeChild) {
        // eslint-disable-next-line no-await-in-loop
        await new Promise((r) => setTimeout(r, 50));
      }
    }
    if (shouldPause(batch) && !stoppingAll && !batch.cancelRequested) {
      markBatchPaused(batch);
    } else {
      batch.ended = true;
      batch.status = stoppingAll || batch.cancelRequested ? 'stopped' : 'finished';
      batch.finishedAt = nowIso();
    }
    emitUpdate();
  }

  function startBatch({ root, name, files, owner } = {}) {
    if (!root || !Array.isArray(files) || files.length === 0) {
      throw new Error('请先选择包含 PSD 的文件夹');
    }
    if (isOutputDirName(path.basename(root))) {
      throw new Error('请选择原件所在的文件夹');
    }
    // A previous logout/quit stop must not permanently block new batches after re-login.
    stoppingAll = false;
    pausingAll = false;
    if (owner) {
      ownerIdentity = normalizeIdentity(owner);
    }
    const sourceRoot = path.resolve(root);
    const outputRoot = path.join(path.dirname(sourceRoot), outputDirNameForSource(sourceRoot));
    const id = crypto.randomBytes(8).toString('hex');
    const batchFiles = files.map((f) => {
      const safe = safeRelativeInside(sourceRoot, f.relative);
      return {
        absolute: safe.absolute,
        relative: safe.relative,
        bytes: f.bytes || 0,
        state: 'queued',
        stage: null,
        detail: '排队中',
        output: null,
        error: null,
      };
    });
    const batch = {
      id,
      name: name || path.basename(sourceRoot),
      sourceRoot,
      outputRoot,
      createdAt: nowIso(),
      status: 'queued',
      ended: false,
      cancelRequested: false,
      pauseRequested: false,
      files: batchFiles,
    };
    batches.set(id, batch);
    emitUpdate();
    queue = queue.then(() => processBatch(batch)).catch((err) => {
      batch.status = 'finished';
      batch.ended = true;
      batch.error = err.message;
      emitUpdate();
    });
    return { id, outputRoot };
  }

  async function requestPauseAll() {
    if (![...batches.values()].some((b) => !b.ended)) {
      return snapshot();
    }
    pausingAll = true;
    stoppingAll = false;
    for (const batch of batches.values()) {
      if (batch.ended) continue;
      batch.pauseRequested = true;
      batch.cancelRequested = false;
    }
    if (activeChild) {
      try {
        await killProcessTree(activeChild);
      } catch {
        /* best-effort */
      }
    }
    try {
      await queue;
    } catch {
      /* ignore prior batch errors */
    }
    for (const batch of batches.values()) {
      if (batch.ended) continue;
      markBatchPaused(batch);
    }
    emitUpdate();
    return snapshot();
  }

  function resumeAll() {
    pausingAll = false;
    stoppingAll = false;
    const paused = [...batches.values()].filter((b) => !b.ended && b.status === 'paused');
    for (const batch of paused) {
      batch.pauseRequested = false;
      batch.cancelRequested = false;
      for (const file of batch.files) {
        if (file.state === 'queued') {
          file.detail = '排队中';
        }
      }
      queue = queue.then(() => processBatch(batch)).catch((err) => {
        batch.status = 'finished';
        batch.ended = true;
        batch.error = err.message;
        emitUpdate();
      });
    }
    emitUpdate();
    return snapshot();
  }

  async function requestStopAll(reason) {
    pausingAll = false;
    stoppingAll = true;
    const stopDetail = reason === 'logout' ? '已因退出登录停止' : reason === 'quit' ? '已因退出应用停止' : '已停止';
    for (const batch of batches.values()) {
      if (batch.ended) continue;
      batch.cancelRequested = true;
      batch.pauseRequested = false;
      for (const file of batch.files) {
        if (file.state === 'queued') {
          file.detail = stopDetail;
        } else if (file.state === 'processing') {
          file.state = 'cut_failed';
          file.error = stopDetail;
          file.detail = stopDetail;
          file.endedAt = nowIso();
        }
      }
    }
    if (activeChild) {
      try {
        await killProcessTree(activeChild);
      } catch {
        /* best-effort */
      }
      activeChild = null;
    }
    try {
      await queue;
    } catch {
      /* ignore */
    }
    for (const batch of batches.values()) {
      if (batch.ended) continue;
      batch.ended = true;
      batch.status = 'stopped';
      batch.finishedAt = nowIso();
    }
    emitUpdate();
  }

  async function clearAll() {
    await requestStopAll('quit');
    batches.clear();
    ownerIdentity = null;
    pausingAll = false;
    stoppingAll = false;
    emitUpdate();
    return snapshot();
  }

  async function discardUnfinished() {
    await requestStopAll('logout');
    for (const [id, batch] of [...batches.entries()]) {
      if (batch.status !== 'finished') {
        batches.delete(id);
      }
    }
    emitUpdate();
    return snapshot();
  }

  async function resolveOwnerAfterLogin(identity) {
    const next = normalizeIdentity(identity);
    const paused = [...batches.values()].filter((b) => !b.ended && b.status === 'paused');
    const unfinished = [...batches.values()].filter((b) => !b.ended);
    if (unfinished.length === 0) {
      ownerIdentity = next;
      return { resumeAvailable: false, cleared: false, pausedCount: 0 };
    }
    // No owner stamped yet: keep unfinished and let the same-session user resume.
    const sameAccount = !ownerIdentity || identitiesMatch(ownerIdentity, next);
    if (sameAccount) {
      ownerIdentity = next;
      return {
        resumeAvailable: paused.length > 0 || unfinished.length > 0,
        cleared: false,
        pausedCount: paused.length,
      };
    }
    await discardUnfinished();
    ownerIdentity = next;
    return { resumeAvailable: false, cleared: true, pausedCount: 0 };
  }

  function hasUnfinished() {
    return [...batches.values()].some((b) => !b.ended);
  }

  function hasPaused() {
    return [...batches.values()].some((b) => !b.ended && b.status === 'paused');
  }

  function dismissBatch(id) {
    const batch = batches.get(id);
    if (!batch) {
      throw new Error('批次不存在');
    }
    if (!batch.ended) {
      throw new Error('批次未结束，不能关掉');
    }
    batches.delete(id);
    emitUpdate();
    return snapshot();
  }

  function setOwner(identity) {
    ownerIdentity = normalizeIdentity(identity);
  }

  function getOwner() {
    return ownerIdentity ? { ...ownerIdentity } : null;
  }

  return {
    pickDirectory,
    startBatch,
    getStatus: snapshot,
    dismissBatch,
    requestStopAll,
    requestPauseAll,
    resumeAll,
    clearAll,
    discardUnfinished,
    resolveOwnerAfterLogin,
    hasUnfinished,
    hasPaused,
    setOwner,
    getOwner,
    OUTPUT_DIR_NAME,
    OUTPUT_DIR_SUFFIX,
  };
}

module.exports = {
  createBatchManager,
  walkPsdFiles,
  OUTPUT_DIR_NAME,
  OUTPUT_DIR_SUFFIX,
  outputDirNameForSource,
  isOutputDirName,
  assertPathInside,
  safeRelativeInside,
  normalizeIdentity,
  identitiesMatch,
};

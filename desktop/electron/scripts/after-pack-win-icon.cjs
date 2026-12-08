'use strict';

/**
 * electron-builder afterPack: embed resources/icon.ico into the Windows exe.
 * Needed because win.signAndEditExecutable is false (avoids winCodeSign symlink
 * privilege failures on this machine), which also skips builder's built-in rcedit.
 */
const fs = require('fs');
const path = require('path');
const { spawnSync } = require('child_process');

function findRcedit() {
  const cacheRoot = path.join(process.env.LOCALAPPDATA || '', 'electron-builder', 'Cache', 'winCodeSign');
  if (!cacheRoot || !fs.existsSync(cacheRoot)) return null;
  const matches = [];
  const stack = [cacheRoot];
  while (stack.length) {
    const dir = stack.pop();
    let entries;
    try {
      entries = fs.readdirSync(dir, { withFileTypes: true });
    } catch {
      continue;
    }
    for (const entry of entries) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) stack.push(full);
      else if (entry.isFile() && /^rcedit-x64\.exe$/i.test(entry.name)) matches.push(full);
    }
  }
  matches.sort();
  return matches.length ? matches[matches.length - 1] : null;
}

exports.default = async function afterPack(context) {
  if (context.electronPlatformName !== 'win32') return;

  const iconPath = path.join(__dirname, '..', 'resources', 'icon.ico');
  if (!fs.existsSync(iconPath)) {
    console.warn(`[after-pack-win-icon] missing ${iconPath}; run scripts/gen-win-icon.ps1`);
    return;
  }

  const productName = context.packager.appInfo.productFilename;
  const exePath = path.join(context.appOutDir, `${productName}.exe`);
  if (!fs.existsSync(exePath)) {
    console.warn(`[after-pack-win-icon] missing exe: ${exePath}`);
    return;
  }

  const rcedit = findRcedit();
  if (!rcedit) {
    console.warn('[after-pack-win-icon] rcedit-x64.exe not found under electron-builder Cache/winCodeSign');
    return;
  }

  const result = spawnSync(rcedit, [exePath, '--set-icon', iconPath], {
    encoding: 'utf8',
    windowsHide: true,
  });
  if (result.status !== 0) {
    const detail = (result.stderr || result.stdout || '').trim() || `exit ${result.status}`;
    throw new Error(`[after-pack-win-icon] rcedit failed: ${detail}`);
  }
  console.log(`[after-pack-win-icon] set icon -> ${exePath}`);
};

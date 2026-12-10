'use strict';

/**
 * electron-builder afterPack (Windows):
 * - Embed resources/icon.ico into the packaged exe
 * - Stamp ProductName / FileDescription so Task Manager shows the brand
 *   (not "Electron")
 *
 * Needed because win.signAndEditExecutable is false (avoids winCodeSign symlink
 * privilege failures on this machine), which also skips builder's built-in rcedit.
 *
 * Prefer rcedit-x64.exe bundled with the npm `rcedit` package so GitHub Actions
 * does not depend on the winCodeSign cache. Fail the build if branding cannot be set.
 */
const fs = require('fs');
const path = require('path');
const { spawnSync } = require('child_process');

const DEFAULT_BRAND = 'JOMALL 裁片工坊';

function findRceditCandidates() {
  const found = [];
  const npmBin = path.join(__dirname, '..', 'node_modules', 'rcedit', 'bin', 'rcedit-x64.exe');
  if (fs.existsSync(npmBin)) found.push(npmBin);

  const cacheRoot = path.join(process.env.LOCALAPPDATA || '', 'electron-builder', 'Cache', 'winCodeSign');
  if (cacheRoot && fs.existsSync(cacheRoot)) {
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
        else if (entry.isFile() && /^rcedit-x64\.exe$/i.test(entry.name)) found.push(full);
      }
    }
  }
  return found;
}

function runRcedit(rceditPath, exePath, args) {
  const result = spawnSync(rceditPath, [exePath, ...args], {
    encoding: 'utf8',
    windowsHide: true,
  });
  if (result.status !== 0) {
    const detail = (result.stderr || result.stdout || '').trim() || `exit ${result.status}`;
    throw new Error(`[after-pack-win-icon] rcedit failed (${rceditPath}): ${detail}`);
  }
}

exports.default = async function afterPack(context) {
  if (context.electronPlatformName !== 'win32') return;

  const iconPath = path.join(__dirname, '..', 'resources', 'icon.ico');
  if (!fs.existsSync(iconPath)) {
    throw new Error(`[after-pack-win-icon] missing ${iconPath}; run scripts/gen-win-icon.ps1`);
  }

  const appInfo = context.packager.appInfo;
  const productFilename = appInfo.productFilename;
  const brandName = String(appInfo.productName || DEFAULT_BRAND).trim() || DEFAULT_BRAND;
  const exePath = path.join(context.appOutDir, `${productFilename}.exe`);
  if (!fs.existsSync(exePath)) {
    throw new Error(`[after-pack-win-icon] missing exe: ${exePath}`);
  }

  const candidates = findRceditCandidates();
  if (!candidates.length) {
    throw new Error(
      '[after-pack-win-icon] rcedit-x64.exe not found; install devDependency `rcedit` (npm i -D rcedit)',
    );
  }

  const rceditPath = candidates[0];
  const exeBase = path.basename(exePath);
  runRcedit(rceditPath, exePath, [
    '--set-icon',
    iconPath,
    '--set-version-string',
    'ProductName',
    brandName,
    '--set-version-string',
    'FileDescription',
    brandName,
    '--set-version-string',
    'CompanyName',
    'jomall',
    '--set-version-string',
    'InternalName',
    productFilename,
    '--set-version-string',
    'OriginalFilename',
    exeBase,
  ]);
  console.log(`[after-pack-win-icon] branded "${brandName}" + icon via ${rceditPath} -> ${exePath}`);
};

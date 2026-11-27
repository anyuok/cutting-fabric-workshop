import fs from 'node:fs';
import path from 'node:path';

export function ensureDir(dir) {
  fs.mkdirSync(dir, { recursive: true });
}

export function walkFiles(dir, options = {}) {
  const { skip = [] } = options;
  const result = [];
  if (!fs.existsSync(dir)) return result;
  const entries = fs.readdirSync(dir, { withFileTypes: true });
  for (const entry of entries) {
    if (skip.includes(entry.name)) continue;
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      result.push(...walkFiles(full, options));
    } else if (entry.isFile()) {
      result.push(full);
    }
  }
  return result;
}

export function isProbablyText(file) {
  const sample = fs.readFileSync(file).subarray(0, 4096);
  return !sample.includes(0);
}

export function toPosix(p) {
  return p.split(path.sep).join('/');
}

export function relPosix(root, file) {
  return toPosix(path.relative(root, file));
}

export function readText(file) {
  return fs.readFileSync(file, 'utf8');
}

export function writeText(file, text) {
  ensureDir(path.dirname(file));
  fs.writeFileSync(file, text, 'utf8');
}

export function copyDir(from, to) {
  fs.cpSync(from, to, { recursive: true });
}

export function rmDir(dir) {
  fs.rmSync(dir, { recursive: true, force: true });
}

export function listDirs(dir) {
  if (!fs.existsSync(dir)) return [];
  return fs.readdirSync(dir, { withFileTypes: true })
    .filter((e) => e.isDirectory())
    .map((e) => e.name);
}

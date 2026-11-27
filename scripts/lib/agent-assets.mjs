import fs from 'node:fs';
import path from 'node:path';
import { copyDir, listDirs, rmDir, walkFiles, relPosix, readText } from './fs-utils.mjs';

export const GENERATED_DIRS = ['.claude/skills', '.codex/skills', '.workbuddy/skills'];

function collectFiles(root) {
  const files = new Map();
  for (const file of walkFiles(root)) {
    files.set(relPosix(root, file), readText(file));
  }
  return files;
}

export function syncAgentAssets(root, options = {}) {
  const { check = false } = options;
  const sourceRoot = path.join(root, 'agent', 'skills');
  const skills = listDirs(sourceRoot);
  const drift = [];
  const copied = [];

  for (const targetRel of GENERATED_DIRS) {
    const targetRoot = path.join(root, targetRel);
    if (check) {
      const expected = new Map();
      for (const skill of skills) {
        const src = path.join(sourceRoot, skill);
        for (const file of walkFiles(src)) {
          expected.set(path.posix.join(skill, relPosix(src, file)), readText(file));
        }
      }
      const actual = fs.existsSync(targetRoot) ? collectFiles(targetRoot) : new Map();
      for (const [key, value] of expected) {
        if (!actual.has(key)) drift.push(`${targetRel}/${key} 缺失`);
        else if (actual.get(key) !== value) drift.push(`${targetRel}/${key} 内容漂移`);
      }
      for (const key of actual.keys()) {
        if (!expected.has(key)) drift.push(`${targetRel}/${key} 多出文件`);
      }
      continue;
    }

    rmDir(targetRoot);
    for (const skill of skills) {
      copyDir(path.join(sourceRoot, skill), path.join(targetRoot, skill));
      copied.push(`${targetRel}/${skill}`);
    }
  }

  return { ok: drift.length === 0, drift, copied, skills };
}

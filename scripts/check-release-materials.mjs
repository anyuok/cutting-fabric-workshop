#!/usr/bin/env node
import fs from 'node:fs';
import path from 'node:path';

function argValue(name, fallback) {
  const index = process.argv.indexOf(name);
  return index > -1 ? process.argv[index + 1] : fallback;
}

const root = path.resolve(process.cwd(), argValue('--root', '.'));
const allowTodo = process.argv.includes('--allow-todo');

const expected = [
  '01-功能说明.md',
  '02-接口契约.md',
  '03-权限清单.md',
  '04-依赖说明.md',
  '05-数据说明.md',
  '06-计费配置说明.md',
  '07-安全自检.md',
  '08-升级与回滚.md',
  '09-运维说明.md',
  '10-退役预案.md',
];

const materialDir = path.join(root, 'docs', '04-发布材料');
const prd = path.join(root, 'docs', '01-需求', 'PRD-v0.1.md');
const manifest = path.join(root, 'manifest.yaml');
const failures = [];

if (!fs.existsSync(manifest)) failures.push('缺少 manifest.yaml');
if (!fs.existsSync(prd)) failures.push('缺少 docs/01-需求/PRD-v0.1.md');

const rows = [];
for (const name of expected) {
  const file = path.join(materialDir, name);
  if (!fs.existsSync(file)) {
    failures.push(`缺少发布材料：${name}`);
    rows.push([name, 'MISSING', '']);
    continue;
  }
  const text = fs.readFileSync(file, 'utf8');
  if (!text.trim()) {
    failures.push(`发布材料为空：${name}`);
    rows.push([name, 'EMPTY', '0']);
    continue;
  }
  const todo = /<!--\s*TODO|TODO|待填|TBD/i.test(text);
  if (todo && !allowTodo) {
    failures.push(`发布材料仍有未填内容：${name}`);
    rows.push([name, 'TODO', String(text.length)]);
  } else {
    rows.push([name, todo ? 'TODO(allow)' : 'OK', String(text.length)]);
  }
}

console.log(`发布材料检查：${materialDir}`);
for (const [name, status, size] of rows) {
  console.log(`  ${status.padEnd(12)} ${name} ${size ? `(${size} chars)` : ''}`);
}

if (failures.length) {
  console.error('\n[ERROR] 发布材料未就绪：');
  for (const failure of failures) console.error(`  - ${failure}`);
  process.exit(1);
}

console.log('\n[OK] 十项发布材料齐全。');

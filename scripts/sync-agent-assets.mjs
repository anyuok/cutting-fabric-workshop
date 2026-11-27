#!/usr/bin/env node
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { syncAgentAssets } from './lib/agent-assets.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const rootArgIndex = process.argv.indexOf('--root');
const root = rootArgIndex > -1
  ? path.resolve(process.cwd(), process.argv[rootArgIndex + 1])
  : path.resolve(__dirname, '..');
const check = process.argv.includes('--check');

const result = syncAgentAssets(root, { check });

if (check) {
  if (result.ok) {
    console.log(`[OK] Agent 技能副本一致（${result.skills.length} 个技能）`);
  } else {
    console.error('[DRIFT] Agent 技能副本与 agent/skills 不一致：');
    for (const item of result.drift) console.error(`  - ${item}`);
    console.error('运行 `npm run sync:agents` 重新生成。');
    process.exit(1);
  }
} else {
  console.log(`[OK] 已同步 ${result.skills.length} 个技能到 .claude/.codex/.workbuddy`);
  for (const item of result.copied) console.log(`  - ${item}`);
}

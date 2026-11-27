#!/usr/bin/env node
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';

const root = process.cwd();

function run(script, args = []) {
  const result = spawnSync(process.execPath, [path.join(root, 'scripts', script), ...args], {
    cwd: root,
    encoding: 'utf8',
    stdio: 'inherit',
  });
  if (result.status !== 0) process.exit(result.status || 1);
}

const currentPlan = 'docs/07-计划/REQ-01-总计划.md';
const generatedPlan = 'docs/07-计划/插件实现任务板-v0.1.md';
const plan = fs.existsSync(path.join(root, currentPlan)) ? currentPlan : generatedPlan;

for (const required of [
  'AGENTS.md',
  'PLUGIN_AI.md',
  plan,
]) {
  if (!fs.existsSync(path.join(root, required))) {
    console.error(`[ERROR] 缺少 ${required}`);
    process.exit(1);
  }
}

run('sync-agent-assets.mjs', ['--check']);
if (fs.existsSync(path.join(root, 'manifest.yaml'))) {
  for (const required of ['docs/01-需求/PRD-v0.1.md', 'docs/01-需求/requirements.json']) {
    if (!fs.existsSync(path.join(root, required))) {
      console.error(`[ERROR] 运行形态缺少 ${required}`);
      process.exit(1);
    }
  }
  run('validate-manifest.mjs');
  run('check-release-materials.mjs', ['--allow-todo']);
  console.log('[OK] 运行形态项目检查通过');
} else {
  const hasProjectDocs = fs.existsSync(path.join(root, 'docs/00-项目级/项目总览-v0.1.md'))
    && ['docs/01-需求/REQ-01-需求.md', 'docs/01-需求/当前需求-v0.1.md']
      .some((required) => fs.existsSync(path.join(root, required)));
  const hasGeneratedDocs = ['docs/01-需求/PRD-v0.1.md', 'docs/01-需求/requirements.json']
    .every((required) => fs.existsSync(path.join(root, required)));
  if (!hasProjectDocs && !hasGeneratedDocs) {
    console.error('[ERROR] 文档模式缺少总览与当前需求，或生成项目的 PRD 与需求账本');
    process.exit(1);
  }
  if (fs.existsSync(path.join(root, 'services'))) {
    console.error('[ERROR] 文档模式不应存在 services/；请先明确页面/API 后再补建运行结构');
    process.exit(1);
  }
  console.log('[OK] 需求文档模式检查通过（未要求 manifest）');
}

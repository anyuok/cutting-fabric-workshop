#!/usr/bin/env node
import fs from 'node:fs';
import path from 'node:path';

const SEVERITY_ORDER = { P0: 0, P1: 1, P2: 2, P3: 3 };
const BLOCKING = new Set(['P0', 'P1']);
const REQUIRED = ['id', 'ruleId', 'severity', 'file', 'line', 'claim', 'evidence', 'status'];
const STATUSES = new Set(['open', 'fixed', 'rejected', 'false_positive', 'accepted_risk', 'advisory']);

function parseArgs(argv) {
  const args = {};
  for (let i = 0; i < argv.length; i += 1) {
    if (!argv[i].startsWith('--')) continue;
    const key = argv[i].slice(2);
    const next = argv[i + 1];
    args[key] = next && !next.startsWith('--') ? (i += 1, next) : true;
  }
  return args;
}

function readJson(file, label) {
  if (!file) throw new Error(`缺少参数：${label}`);
  if (!fs.existsSync(file)) throw new Error(`${label} 文件不存在：${file}`);
  try {
    return JSON.parse(fs.readFileSync(file, 'utf8'));
  } catch (error) {
    throw new Error(`${label} 不是合法 JSON：${error.message}`);
  }
}

function validate(doc, label, expectedRole) {
  const problems = [];
  if (!doc.reviewId) problems.push('缺少 reviewId');
  if (doc.role !== expectedRole) problems.push(`role 必须为 ${expectedRole}`);
  if (!doc.identity) problems.push('缺少 identity');
  if (!Array.isArray(doc.findings)) problems.push('findings 必须是数组');
  if (doc.responses !== undefined && !Array.isArray(doc.responses)) problems.push('responses 必须是数组');
  for (const [index, item] of (doc.findings ?? []).entries()) {
    const at = `${label}.findings[${index}]`;
    for (const key of REQUIRED) {
      if (item[key] === undefined || item[key] === '') problems.push(`${at} 缺少 ${key}`);
    }
    if (item.severity && !(item.severity in SEVERITY_ORDER)) problems.push(`${at} severity 非法：${item.severity}`);
    if (item.status && !STATUSES.has(item.status)) problems.push(`${at} status 非法：${item.status}`);
    if (item.status === 'accepted_risk') {
      for (const key of ['approvedBy', 'approvalEvidence', 'mitigation', 'rollbackPlan']) {
        if (!item[key]) problems.push(`${at} accepted_risk 缺少 ${key}`);
      }
    }
  }
  return problems;
}

function dedupe(findings) {
  const map = new Map();
  for (const item of findings) {
    const key = `${item.file}:${item.line}:${item.ruleId}`;
    const exists = map.get(key);
    if (!exists) {
      map.set(key, item);
      continue;
    }
    const keep = STATUSES.has(item.status) && item.status !== 'open' ? item : exists;
    map.set(key, { ...exists, ...keep, response: keep.response ?? exists.response });
  }
  return [...map.values()];
}

function main() {
  const args = parseArgs(process.argv.slice(2));
  const critic = readJson(args.critic, '--critic');
  const proposer = args.proposer ? readJson(args.proposer, '--proposer') : null;

  const problems = validate(critic, 'critic', 'critic');
  if (proposer) problems.push(...validate(proposer, 'proposer', 'proposer'));
  if (proposer && critic.identity === proposer.identity) problems.push('critic 与 proposer identity 不得相同');
  if (problems.length) {
    console.error('[FAIL] 评审产物不合规：');
    for (const problem of problems) console.error(`  - ${problem}`);
    process.exit(2);
  }

  const responses = new Map([
    ...(proposer?.findings ?? []).map((item) => [item.id, item]),
    ...(proposer?.responses ?? []).map((item) => [item.id, item]),
  ]);
  const findings = dedupe(critic.findings ?? [])
    .map((item) => ({ ...item, response: item.response ?? responses.get(item.id)?.response }))
    .sort((a, b) => SEVERITY_ORDER[a.severity] - SEVERITY_ORDER[b.severity] || a.file.localeCompare(b.file));

  const pendingReview = findings.filter((item) => item.status === 'fixed' && item.verifiedBy !== critic.identity);
  const blocking = findings.filter((item) => BLOCKING.has(item.severity) && (
    item.status === 'open' || pendingReview.includes(item)
  ));
  const counts = findings.reduce((acc, item) => ({ ...acc, [item.severity]: (acc[item.severity] ?? 0) + 1 }), {});
  const verdict = blocking.length ? 'BLOCK' : 'PASS';

  const lines = [
    `# 对抗性评审报告 · ${critic.reviewId}`,
    '',
    `- 范围：${critic.target?.scope ?? '未声明'}`,
    `- 结论：**${verdict}**${blocking.length ? `（${blocking.length} 条 P0/P1 未关闭）` : '（无未关闭的 P0/P1）'}`,
    `- 统计：P0 ${counts.P0 ?? 0} · P1 ${counts.P1 ?? 0} · P2 ${counts.P2 ?? 0} · P3 ${counts.P3 ?? 0}`,
    '',
    '## 阻塞项',
    '',
  ];

  if (blocking.length === 0) {
    lines.push('无。');
  } else {
    lines.push('| ID | 级别 | 位置 | 问题 | 证据 | 建议 |', '| --- | --- | --- | --- | --- | --- |');
    for (const item of blocking) {
      lines.push(`| ${item.id} | ${item.severity} | ${item.file}:${item.line} | ${item.claim} | ${item.evidence} | ${item.suggestion ?? '-'} |`);
    }
  }

  lines.push('', '## 全部条目', '', '| ID | 级别 | 状态 | 位置 | 问题 | 回应 |', '| --- | --- | --- | --- | --- | --- |');
  for (const item of findings) {
    lines.push(`| ${item.id} | ${item.severity} | ${item.status}${item.verifiedBy ? '（已复核）' : ''} | ${item.file}:${item.line} | ${item.claim} | ${(item.response ?? '-').replace(/\|/g, '\\|')} |`);
  }

  if (pendingReview.length) {
    lines.push('', '## 待复核（提议者称已修复）', '');
    for (const item of pendingReview) lines.push(`- ${item.id} ${item.file}:${item.line} → 需攻击者复核后才能关闭`);
  }

  const outFile = args.out ? path.resolve(args.out) : path.join(path.dirname(path.resolve(args.critic)), 'report.md');
  fs.mkdirSync(path.dirname(outFile), { recursive: true });
  fs.writeFileSync(outFile, `${lines.join('\n')}\n`, 'utf8');

  console.log(`[${verdict}] ${outFile}`);
  if (blocking.length) {
    for (const item of blocking) console.log(`  ${item.severity} ${item.id} ${item.file}:${item.line} ${item.claim}`);
  }
  process.exit(blocking.length ? 1 : 0);
}

main();

import test from 'node:test';
import assert from 'node:assert/strict';
import { generateDashboard } from '../scripts/generate-progress-dashboard.mjs';

const tasks = [
  { id: 'P-01', title: '<script>alert(1)</script>', status: '进行中', basis: '依据', evidence: '证据', changes: '记录' },
  { id: 'P-02', title: '第二项', status: '阻塞', basis: '依据', evidence: '证据', changes: '记录' },
  { id: 'P-03', title: '第三项', status: '待验证', basis: '依据', evidence: '证据', changes: '记录' },
];

const roadmap = {
  version: 1,
  stages: [
    { id: 'scope', title: '需求阶段', order: 1, tasks: ['P-01'] },
    { id: 'build', title: '实现阶段', order: 2, tasks: ['P-02', 'P-03'] },
  ],
  dependencies: [{ from: 'P-01', to: 'P-02' }],
};

const html = generateDashboard(tasks, roadmap, {
  generatedAt: '2026-11-30T00:00:00.000Z',
  source: '插件实现任务板-v0.1.md',
});

test('escapes task content and has no network or form entry', () => {
  assert.match(html, /&lt;script&gt;alert\(1\)&lt;\/script&gt;/);
  assert.doesNotMatch(html, /<script>alert\(1\)<\/script>/);
  assert.doesNotMatch(html, /https?:\/\//i);
  assert.doesNotMatch(html, /<form\b|formaction=|action=/i);
});

test('renders totals from the same task array', () => {
  assert.match(html, /data-total="3"/);
  assert.match(html, /data-status-count="进行中">1</);
  assert.match(html, /data-status-count="阻塞">1</);
  assert.match(html, /data-status-count="待验证">1</);
});

test('renders every task card exactly once', () => {
  for (const task of tasks) {
    assert.equal(html.match(new RegExp(`data-task-id="${task.id}"`, 'g'))?.length, 1);
  }
});

test('renders stage cards, grid canvas and explicit SVG dependency edges', () => {
  assert.equal((html.match(/class="stage-card/g) ?? []).length, 2);
  assert.match(html, /class="roadmap-canvas"/);
  assert.match(html, /class="dependency-layer"/);
  assert.match(html, /data-from="P-01" data-to="P-02"/);
  assert.doesNotMatch(html, /data-from="P-02" data-to="P-03"/);
  assert.match(html, /linear-gradient/);
});

test('includes static status filters and read-only/print guidance', () => {
  for (const status of ['全部', '完成', '进行中', '待开始', '待验证', '阻塞']) {
    assert.match(html, new RegExp(`data-filter="${status}"`));
  }
  assert.match(html, /只读/);
  assert.match(html, /打印/);
  assert.match(html, /window\.print/);
});

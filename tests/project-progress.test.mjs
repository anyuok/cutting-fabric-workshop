import test from 'node:test';
import assert from 'node:assert/strict';
import {
  parseTaskBoard,
  validateRoadmap,
  buildDependencyGraph,
} from '../scripts/lib/project-progress.mjs';

const board = (rows) => `# board\n\n| 任务编号 | 任务 | 状态 | 技术依据 | 证据 | 变更记录 |\n|---|---|---|---|---|---|\n${rows.join('\n')}\n`;

const row = (id, status = '待开始', title = '任务') =>
  `| ${id} | ${title} | ${status} | 依据 | 证据 | 记录 |`;

const roadmap = (tasks, dependencies = []) => ({
  version: 1,
  stages: [{ id: 'one', title: '阶段', order: 1, tasks }],
  dependencies,
});

test('parses the single six-column task table and removes BOM', () => {
  const tasks = parseTaskBoard(`\uFEFF${board([row('P-01'), row('P-02', '进行中', '第二项')])}`);
  assert.deepEqual(tasks.map(({ id, title, status }) => ({ id, title, status })), [
    { id: 'P-01', title: '任务', status: '待开始' },
    { id: 'P-02', title: '第二项', status: '进行中' },
  ]);
});

test('rejects unknown status with a line number', () => {
  assert.throws(() => parseTaskBoard(board([row('P-01', '未知')])), /第 5 行.*未知状态/);
});

test('rejects duplicate task IDs', () => {
  assert.throws(() => parseTaskBoard(board([row('P-01'), row('P-01')])), /重复任务编号 P-01/);
});

test('rejects ambiguous task rows', () => {
  assert.throws(() => parseTaskBoard(board(['| P-01 | 少一列 | 待开始 | 依据 | 证据 |'])), /第 5 行.*六列/);
});

test('rejects unmapped and multiply mapped tasks', () => {
  const tasks = parseTaskBoard(board([row('P-01'), row('P-02')]));
  assert.throws(() => validateRoadmap(tasks, roadmap(['P-01'])), /未映射任务 P-02/);
  assert.throws(
    () => validateRoadmap(tasks, { version: 1, stages: [
      { id: 'a', title: 'A', order: 1, tasks: ['P-01', 'P-02'] },
      { id: 'b', title: 'B', order: 2, tasks: ['P-02'] },
    ], dependencies: [] }),
    /重复映射任务 P-02/,
  );
});

test('rejects dangling, self, duplicate and cyclic dependencies', () => {
  const tasks = parseTaskBoard(board([row('P-01'), row('P-02')]));
  assert.throws(() => buildDependencyGraph(tasks, roadmap(['P-01', 'P-02'], [{ from: 'P-99', to: 'P-02' }])), /悬空依赖/);
  assert.throws(() => buildDependencyGraph(tasks, roadmap(['P-01', 'P-02'], [{ from: 'P-01', to: 'P-01' }])), /自依赖/);
  assert.throws(() => buildDependencyGraph(tasks, roadmap(['P-01', 'P-02'], [
    { from: 'P-01', to: 'P-02' }, { from: 'P-01', to: 'P-02' },
  ])), /重复依赖/);
  assert.throws(() => buildDependencyGraph(tasks, roadmap(['P-01', 'P-02'], [
    { from: 'P-01', to: 'P-02' }, { from: 'P-02', to: 'P-01' },
  ])), /循环依赖/);
});

const ALLOWED_STATUSES = new Set(['完成', '进行中', '待开始', '待验证', '阻塞']);
const TASK_HEADER = ['任务编号', '任务', '状态', '技术依据', '证据', '变更记录'];

function cells(line) {
  if (!line.trim().startsWith('|') || !line.trim().endsWith('|')) return null;
  return line.trim().slice(1, -1).split('|').map((cell) => cell.trim());
}

function isSeparator(row) {
  return row?.length === 6 && row.every((value) => /^:?-{3,}:?$/.test(value));
}

export function parseTaskBoard(markdown) {
  if (typeof markdown !== 'string') throw new TypeError('任务板内容必须是字符串');
  const lines = markdown.replace(/^\uFEFF/, '').split(/\r?\n/);
  const headerIndex = lines.findIndex((line) => {
    const row = cells(line);
    return row?.length === 6 && row.every((value, index) => value === TASK_HEADER[index]);
  });
  if (headerIndex < 0) throw new Error('未找到唯一六列表任务表头');
  const secondHeader = lines.findIndex((line, index) => index > headerIndex && (() => {
    const row = cells(line);
    return row?.length === 6 && row.every((value, cellIndex) => value === TASK_HEADER[cellIndex]);
  })());
  if (secondHeader >= 0) throw new Error(`发现多个任务表，第二个表头位于第 ${secondHeader + 1} 行`);
  if (!isSeparator(cells(lines[headerIndex + 1] ?? ''))) {
    throw new Error(`第 ${headerIndex + 2} 行必须是六列表分隔行`);
  }

  const tasks = [];
  const seen = new Set();
  for (let index = headerIndex + 2; index < lines.length; index += 1) {
    const line = lines[index];
    if (!line.trim()) break;
    const row = cells(line);
    if (!row) break;
    if (/^P-\d+[A-Z]*\b/.test(row[0] ?? '') && row.length !== 6) {
      throw new Error(`第 ${index + 1} 行任务必须恰好为六列`);
    }
    if (row.length !== 6) break;
    const [id, title, status, basis, evidence, changes] = row;
    if (!/^P-\d+[A-Z]*$/.test(id)) {
      throw new Error(`第 ${index + 1} 行任务编号无效: ${id || '空'}`);
    }
    if (seen.has(id)) throw new Error(`第 ${index + 1} 行存在重复任务编号 ${id}`);
    if (!ALLOWED_STATUSES.has(status)) {
      throw new Error(`第 ${index + 1} 行存在未知状态 ${status || '空'}`);
    }
    if (![title, basis, evidence, changes].every(Boolean)) {
      throw new Error(`第 ${index + 1} 行任务单元格不得为空`);
    }
    seen.add(id);
    tasks.push({ id, title, status, basis, evidence, changes, line: index + 1 });
  }
  if (!tasks.length) throw new Error('任务表没有任务行');
  return tasks;
}

export function validateRoadmap(tasks, roadmap) {
  if (!roadmap || !Array.isArray(roadmap.stages) || !roadmap.stages.length) {
    throw new Error('路线图 stages 必须是非空数组');
  }
  const taskIds = new Set(tasks.map((task) => task.id));
  const mapped = new Set();
  const stageIds = new Set();
  const orders = new Set();
  for (const stage of roadmap.stages) {
    if (!stage?.id || !stage.title || !Number.isFinite(stage.order) || !Array.isArray(stage.tasks)) {
      throw new Error('路线图阶段缺少 id、title、order 或 tasks');
    }
    if (stageIds.has(stage.id)) throw new Error(`重复阶段编号 ${stage.id}`);
    if (orders.has(stage.order)) throw new Error(`重复阶段顺序 ${stage.order}`);
    stageIds.add(stage.id);
    orders.add(stage.order);
    for (const id of stage.tasks) {
      if (!taskIds.has(id)) throw new Error(`路线图引用不存在任务 ${id}`);
      if (mapped.has(id)) throw new Error(`重复映射任务 ${id}`);
      mapped.add(id);
    }
  }
  const missing = tasks.find((task) => !mapped.has(task.id));
  if (missing) throw new Error(`未映射任务 ${missing.id}`);
  return true;
}

export function buildDependencyGraph(tasks, roadmap) {
  validateRoadmap(tasks, roadmap);
  const taskIds = new Set(tasks.map((task) => task.id));
  const edges = Array.isArray(roadmap.dependencies) ? roadmap.dependencies : [];
  const edgeKeys = new Set();
  const outgoing = new Map(tasks.map((task) => [task.id, []]));
  const indegree = new Map(tasks.map((task) => [task.id, 0]));
  for (const edge of edges) {
    const { from, to } = edge ?? {};
    if (!taskIds.has(from) || !taskIds.has(to)) {
      throw new Error(`悬空依赖 ${from ?? '空'} -> ${to ?? '空'}`);
    }
    if (from === to) throw new Error(`自依赖 ${from}`);
    const key = `${from}\u0000${to}`;
    if (edgeKeys.has(key)) throw new Error(`重复依赖 ${from} -> ${to}`);
    edgeKeys.add(key);
    outgoing.get(from).push(to);
    indegree.set(to, indegree.get(to) + 1);
  }

  const queue = [...indegree.entries()].filter(([, count]) => count === 0).map(([id]) => id);
  let visited = 0;
  while (queue.length) {
    const id = queue.shift();
    visited += 1;
    for (const next of outgoing.get(id)) {
      indegree.set(next, indegree.get(next) - 1);
      if (indegree.get(next) === 0) queue.push(next);
    }
  }
  if (visited !== tasks.length) throw new Error('路线图存在循环依赖');
  return { nodes: tasks.map((task) => task.id), edges: edges.map(({ from, to }) => ({ from, to })), outgoing };
}

export { ALLOWED_STATUSES };

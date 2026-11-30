import { readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { parseTaskBoard, validateRoadmap, buildDependencyGraph } from './lib/project-progress.mjs';

const STATUS_ORDER = ['完成', '进行中', '待开始', '待验证', '阻塞'];

function escapeHtml(value) {
  return String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

function progressJudgement(counts) {
  if (counts.get('阻塞')) return '存在阻塞项，请先查看红色任务卡及待确认问题';
  if (counts.get('进行中')) return '项目正在推进，状态以任务板为准';
  if (counts.get('待验证')) return '已有待验证产物，尚不能判定完成';
  return '当前任务尚待启动或已由任务板记录验收';
}

export function generateDashboard(tasks, roadmap, options = {}) {
  validateRoadmap(tasks, roadmap);
  const graph = buildDependencyGraph(tasks, roadmap);
  const generatedAt = options.generatedAt ?? new Date().toISOString();
  if (Number.isNaN(Date.parse(generatedAt))) throw new Error(`无效 generatedAt: ${generatedAt}`);
  const source = options.source ?? '插件实现任务板-v0.1.md';
  const byId = new Map(tasks.map((task) => [task.id, task]));
  const counts = new Map(STATUS_ORDER.map((status) => [status, 0]));
  for (const task of tasks) counts.set(task.status, counts.get(task.status) + 1);
  const stages = [...roadmap.stages].sort((a, b) => a.order - b.order);

  const summaryCards = [
    `<article class="metric" data-total="${tasks.length}"><span>总任务</span><strong>${tasks.length}</strong></article>`,
    ...STATUS_ORDER.map((status) => `<article class="metric status-${escapeHtml(status)}"><span>${escapeHtml(status)}</span><strong data-status-count="${escapeHtml(status)}">${counts.get(status)}</strong></article>`),
  ].join('');

  const stageCards = stages.map((stage) => {
    const stageTasks = stage.tasks.map((id) => byId.get(id));
    const done = stageTasks.filter((task) => task.status === '完成').length;
    const stageStatus = stageTasks.some((task) => task.status === '阻塞') ? '阻塞'
      : stageTasks.some((task) => task.status === '进行中') ? '进行中'
        : stageTasks.some((task) => task.status === '待验证') ? '待验证'
          : done === stageTasks.length ? '完成' : '待开始';
    const cards = stageTasks.map((task) => `<article class="task-card" data-task-id="${escapeHtml(task.id)}" data-status="${escapeHtml(task.status)}">
      <div class="task-heading"><code>${escapeHtml(task.id)}</code><span class="status-dot" aria-hidden="true"></span><span>${escapeHtml(task.status)}</span></div>
      <h3>${escapeHtml(task.title)}</h3>
      <details><summary>依据与证据</summary><p><b>技术依据：</b>${escapeHtml(task.basis)}</p><p><b>证据：</b>${escapeHtml(task.evidence)}</p><p><b>变更：</b>${escapeHtml(task.changes)}</p></details>
    </article>`).join('');
    return `<section class="stage-card" data-stage-id="${escapeHtml(stage.id)}">
      <header><div><span class="eyebrow">阶段 ${stage.order}</span><h2>${escapeHtml(stage.title)}</h2></div><span class="stage-status status-${escapeHtml(stageStatus)}">${escapeHtml(stageStatus)}</span></header>
      <p class="stage-progress">${done} / ${stageTasks.length} 已完成</p>
      <div class="stage-tasks">${cards}</div>
    </section>`;
  }).join('');

  const stageIndex = new Map(stages.flatMap((stage, index) => stage.tasks.map((id) => [id, index])));
  const edges = graph.edges.map((edge, index) => {
    const from = stageIndex.get(edge.from);
    const to = stageIndex.get(edge.to);
    const x1 = 12 + from * 24;
    const x2 = 12 + to * 24;
    const y = 14 + (index % 5) * 7;
    return `<path data-from="${escapeHtml(edge.from)}" data-to="${escapeHtml(edge.to)}" d="M ${x1} ${y} C ${x1 + 8} ${y}, ${x2 - 8} ${y}, ${x2} ${y}" />`;
  }).join('');

  return `<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>裁片工坊插件 V2 · 项目进度总控图</title>
<style>
:root{color-scheme:light;--ink:#172033;--muted:#667085;--line:#d8deea;--paper:#f7f9fc;--blue:#315efb;--green:#238636;--yellow:#b7791f;--red:#c73737;--gray:#667085}*{box-sizing:border-box}body{margin:0;background:#eef2f7;color:var(--ink);font:14px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}button{font:inherit}.shell{max-width:1440px;margin:auto;padding:32px}.hero{background:#14213d;color:white;border-radius:22px;padding:30px;box-shadow:0 16px 40px #17203322}.hero-top{display:flex;justify-content:space-between;gap:24px;align-items:flex-start}.hero h1{margin:.15em 0;font-size:clamp(28px,4vw,48px)}.hero p{margin:.4em 0;color:#d7def0}.print{border:1px solid #ffffff66;background:#ffffff12;color:white;border-radius:10px;padding:9px 14px;cursor:pointer}.metrics{display:grid;grid-template-columns:repeat(6,minmax(110px,1fr));gap:12px;margin-top:24px}.metric{background:#ffffff10;border:1px solid #ffffff22;border-radius:14px;padding:14px}.metric span{display:block;color:#cbd5e1}.metric strong{font-size:28px}.toolbar{display:flex;justify-content:space-between;align-items:center;gap:16px;margin:22px 0}.filters{display:flex;flex-wrap:wrap;gap:8px}.filters button{border:1px solid var(--line);background:white;border-radius:999px;padding:7px 13px;cursor:pointer}.filters button.active{background:var(--blue);border-color:var(--blue);color:white}.source{color:var(--muted)}.source a{color:var(--blue)}.roadmap-canvas{position:relative;overflow:auto;border:1px solid var(--line);border-radius:20px;padding:90px 24px 24px;background-color:var(--paper);background-image:linear-gradient(#dfe5ef66 1px,transparent 1px),linear-gradient(90deg,#dfe5ef66 1px,transparent 1px);background-size:24px 24px}.dependency-layer{position:absolute;left:24px;top:20px;width:calc(100% - 48px);height:64px;overflow:visible;pointer-events:none}.dependency-layer path{fill:none;stroke:#8ea0bd;stroke-width:1.5;marker-end:url(#arrow)}.stages{display:grid;grid-template-columns:repeat(4,minmax(260px,1fr));gap:18px;min-width:1120px}.stage-card{background:#ffffffee;border:1px solid var(--line);border-radius:16px;padding:16px;box-shadow:0 8px 24px #17203310}.stage-card>header{display:flex;justify-content:space-between;gap:10px}.stage-card h2{margin:0}.eyebrow{font-size:12px;color:var(--muted)}.stage-status{height:max-content;border-radius:999px;padding:3px 9px;background:#edf0f5}.stage-progress{color:var(--muted);border-bottom:1px solid #edf0f5;padding-bottom:10px}.stage-tasks{display:grid;gap:10px}.task-card{border-left:4px solid var(--gray);background:#f8fafc;border-radius:8px;padding:11px}.task-card[data-status="完成"]{border-color:var(--green)}.task-card[data-status="进行中"]{border-color:var(--yellow)}.task-card[data-status="阻塞"]{border-color:var(--red)}.task-heading{display:flex;align-items:center;gap:7px;color:var(--muted);font-size:12px}.status-dot{width:8px;height:8px;border-radius:50%;background:currentColor}.task-card h3{font-size:14px;margin:8px 0}.task-card details{color:var(--muted)}.task-card details p{overflow-wrap:anywhere}.empty-stage{display:none;color:var(--muted);font-style:italic}.stage-card.no-match .empty-stage{display:block}.stage-card.no-match .stage-progress{opacity:.55}@media(max-width:800px){.shell{padding:14px}.hero-top{display:block}.print{margin-top:14px}.metrics{grid-template-columns:repeat(2,1fr)}.toolbar{align-items:flex-start;flex-direction:column}}@media print{body{background:white}.shell{max-width:none;padding:0}.print,.filters{display:none}.hero,.roadmap-canvas{box-shadow:none}.roadmap-canvas{overflow:visible}.stages{min-width:0;grid-template-columns:repeat(2,1fr)}}
</style></head><body><main class="shell">
<section class="hero"><div class="hero-top"><div><span>TAILORING CLOTHES · READ ONLY</span><h1>项目进度总控图</h1><p>${escapeHtml(progressJudgement(counts))}</p><p>只读视图 · 生成时间 ${escapeHtml(generatedAt)}</p></div><button class="print" type="button" onclick="window.print()">打印 / 另存为 PDF</button></div><div class="metrics">${summaryCards}</div></section>
<section class="toolbar"><div class="filters" aria-label="按状态筛选">${['全部', ...STATUS_ORDER].map((status, index) => `<button type="button" data-filter="${status}" class="${index === 0 ? 'active' : ''}">${status}</button>`).join('')}</div><div class="source">唯一状态源：<a href="./${escapeHtml(source)}">${escapeHtml(source)}</a></div></section>
<section class="roadmap-canvas"><svg class="dependency-layer" viewBox="0 0 100 64" preserveAspectRatio="none" aria-label="显式任务依赖"><defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" /></marker></defs>${edges}</svg><div class="stages">${stageCards}</div></section>
<p class="source">页面不回写任务状态。更新请编辑任务板并重新运行生成命令；图片可通过本地浏览器截图获得，不上传外部服务。</p>
</main><script>
document.querySelectorAll('[data-filter]').forEach((button)=>button.addEventListener('click',()=>{const filter=button.dataset.filter;document.querySelectorAll('[data-filter]').forEach((item)=>item.classList.toggle('active',item===button));document.querySelectorAll('.stage-card').forEach((stage)=>{let visible=0;stage.querySelectorAll('.task-card').forEach((task)=>{const show=filter==='全部'||task.dataset.status===filter;task.hidden=!show;if(show)visible+=1});stage.classList.toggle('no-match',visible===0)})}));
</script></body></html>`;
}

function option(args, name) {
  const exact = args.indexOf(name);
  if (exact >= 0) return args[exact + 1];
  return args.find((arg) => arg.startsWith(`${name}=`))?.slice(name.length + 1);
}

export async function main(args = process.argv.slice(2)) {
  const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
  const boardPath = path.join(root, 'docs', '07-计划', '插件实现任务板-v0.1.md');
  const roadmapPath = path.join(root, 'docs', '07-计划', '项目路线图.json');
  const outputPath = path.join(root, 'docs', '07-计划', '项目进度总控图.html');
  const [markdown, roadmapText] = await Promise.all([
    readFile(boardPath, 'utf8'),
    readFile(roadmapPath, 'utf8'),
  ]);
  const tasks = parseTaskBoard(markdown);
  const roadmap = JSON.parse(roadmapText.replace(/^\uFEFF/, ''));
  const generatedAt = option(args, '--generated-at') ?? new Date().toISOString();
  const html = generateDashboard(tasks, roadmap, { generatedAt, source: '插件实现任务板-v0.1.md' });
  await writeFile(outputPath, html, 'utf8');
  process.stdout.write(`已生成 ${path.relative(root, outputPath)}（${tasks.length} 个任务）\n`);
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) {
  main().catch((error) => {
    process.stderr.write(`${error.message}\n`);
    process.exitCode = 1;
  });
}

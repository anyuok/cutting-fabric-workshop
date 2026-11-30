# 项目进度总控图 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 从唯一事实源任务板生成离线可交互、可导出的项目进度总控图。

**Architecture:** 使用 Node ESM 脚本解析限定格式的 Markdown 任务表，用独立 JSON 路线映射补充阶段与依赖，生成一个无网络依赖的 HTML 文件。HTML 仅展示已转义的事实源数据，页面不回写任务状态。

**Tech Stack:** Node.js >=16.20、内置 `node:test`、HTML/CSS/原生 JavaScript；不新增依赖。

**Spec:** `docs/superpowers/specs/2026-11-27-project-progress-dashboard-design.md`

## Global Constraints

- `docs/07-计划/插件实现任务板-v0.1.md` 是任务状态唯一事实源；仪表盘只读。
- 未映射任务、未知状态、歧义任务表或无效依赖图必须非零失败。
- 输出无网络请求、无外部资源、无上传；任务文本必须 HTML 转义。
- 只支持单一六列表格及单行单元格；仪表盘自身登记为 P-07 并纳入映射。

## Review Focus

- 含 HTML 标签或脚本的任务文本必须显示为文本，不能执行。
- BOM、空行、表头和非任务表格不能被误解析为任务。
- 映射缺任务、依赖悬空/循环时不得产生部分报告。
- 状态统计与筛选必须以同一已解析任务数组计算，不能出现数量不一致。
- 生成文件不得出现 `http://`、`https://` 或表单提交入口。

---

### Task 1: 任务板解析器和路线映射校验

**Files:**
- Create: `scripts/lib/project-progress.mjs`
- Create: `docs/07-计划/项目路线图.json`
- Create: `tests/project-progress.test.mjs`
- Modify: `docs/07-计划/插件实现任务板-v0.1.md`

- [ ] Write failing tests for six-column task parsing, BOM removal, unknown status, unmapped task, duplicate ID, and invalid dependency failures.
- [ ] Run `node --test tests/project-progress.test.mjs` and observe failure because the parser does not exist.
- [ ] Implement `parseTaskBoard(markdown)`, `validateRoadmap(tasks, roadmap)`, and `buildDependencyGraph(tasks, roadmap)` with descriptive errors.
- [ ] Add P-07 to the task board and map P-01–P-07 exactly once.
- [ ] Re-run `node --test tests/project-progress.test.mjs` and commit `feat: validate progress roadmap inputs`.

### Task 2: 离线总控图画布、连线与筛选

**Files:**
- Create: `scripts/generate-progress-dashboard.mjs`
- Create: `tests/project-progress-dashboard.test.mjs`
- Create: `docs/07-计划/项目进度总控图.html`
- Modify: `package.json`

- [ ] Write failing tests asserting escaped task content, status totals, all task IDs once, no network URL, stage cards, explicit SVG dependency edges, grid canvas, and static filter controls.
- [ ] Run `node --test tests/project-progress-dashboard.test.mjs` and observe failure because the generator is absent.
- [ ] Implement `npm run progress:report` to generate the documented HTML using an optional `--generated-at` argument for deterministic output; use inline CSS/SVG only and derive every edge from the roadmap.
- [ ] Re-run both progress test files plus `npm.cmd run check`, then commit `feat: generate offline progress dashboard`.

### Task 3: 对抗性评审与项目证据

**Files:**
- Create: `reviews/<date>-project-progress-dashboard/critic.json`
- Create: `reviews/<date>-project-progress-dashboard/report.md`
- Modify: `docs/07-计划/插件实现任务板-v0.1.md`

- [ ] Run independent adversarial review over fact-source integrity, parser failure modes, escaping, dependencies and offline output.
- [ ] Fix all P0/P1 findings with a newly failing behavioral test first.
- [ ] Run `node --test tests/project-progress*.test.mjs`, `npm.cmd run check`, `npm.cmd run validate:manifest`, and the review validator.
- [ ] Update P-07 only with the review evidence, then commit `docs: record progress dashboard review`.

## Self-Review

- Task 1 covers parser ambiguity and mapping/graph integrity; Task 2 covers display, escaping, offline delivery and filtering; Task 3 covers mandated independent review and evidence.
- The only public data boundary is parsed task records plus separate roadmap mapping; no task state may be written by generated HTML.

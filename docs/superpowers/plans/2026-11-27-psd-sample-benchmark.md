# PSD 样本与离线基准 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在不上传或提交生产 PSD 的前提下，交付可由插件后端调用的 PSD 样本登记、人工确认、分组校验和离线基准报告能力。

**Architecture:** 新增无框架的 Node ESM 领域模块，使用本地 JSON 清单作为可审计状态存储，并提供 CLI 作为开发和验收入口；以后插件后端只需调用同一组模块。PSD 的实际图层解析被隔离为一个明确的适配器边界：首期能登记文件及其哈希，候选路径由审核人提供或由后续 PSD 解析器提供，未支持的 PSD 特性只记录为需人工处理。商城跳转和宿主 UI 不在本计划中实现。

**Tech Stack:** Node.js >=16.20、内置 `node:test`、内置 `crypto`/`fs`/`path`；不新增运行时依赖。

**Spec:** `docs/superpowers/specs/2026-11-27-psd-sample-benchmark-design.md`

## Global Constraints

- PSD、渲染图、掩码、模型权重、缓存和训练数据不得提交 Git，也不得上传第三方服务。
- `style_id` 本期可选；缺失时只允许按 PSD SHA-256 独立分组，且绝不能据此启用微调或模型。
- 只有人工确认的样本可以出现在训练候选导出中；审核人可修改候选路径或掩码。
- 未识别原图层、有效路径或不受支持 PSD 特性的输入必须保留原因码并进入 `needs_manual_review`。
- 所有模型启用仍须通过独立测试集、回退、许可登记、独立对抗性评审和人工批准；本期不训练、不启用模型。
- 插件商城跳转与宿主接入必须保留为后续需求，本期不实现、不声称已接入。

## Review Focus

- 生产 PSD 或导出图像意外进入仓库时，库和 CLI 必须拒绝将数据根目录置于仓库内，且 `.gitignore` 覆盖本地产物。
- `style_id` 缺失、重复或跨 split 时，训练候选导出必须拒绝而不是推断安全性。
- 人工将候选掩码修正为空、错误文件或缺少身份时，确认操作必须拒绝并保留待审核状态。
- PSD 不可解析、没有候选层或包含首期未支持的结构时，登记必须产生可审计原因码而不是崩溃或伪造样本。
- 微调/启用检查在任何数据不足、缺少独立测试集或缺少人工批准时都必须返回不可启用。

---

### Task 1: 样本清单契约与本地存储护栏

**Files:**
- Create: `contracts/psd-sample-manifest.schema.json`
- Create: `services/api/psd-samples/store.mjs`
- Create: `tests/psd-samples-store.test.mjs`
- Modify: `.gitignore`

**Interfaces:**
- Produces: `createStore({ dataRoot, manifestPath }): SampleStore` with `registerPsd`, `getSample`, and `listSamples` methods.
- Produces: manifest entries with `id`, `psdSha256`, `sourcePath`, `status`, `split`, `styleId`, `audit`, and `issues`.

- [ ] **Step 1: Write failing store tests**

Test `registerPsd` calculates a SHA-256, starts at `needs_manual_review` with a supplied issue code, and rejects a data root located inside the repository.

- [ ] **Step 2: Run the store test to verify it fails**

Run: `node --test tests/psd-samples-store.test.mjs`
Expected: FAIL because the store module does not exist.

- [ ] **Step 3: Implement the JSON schema, git ignore rules, and `createStore`**

Use atomic JSON rewrite through a sibling temporary file; accept only absolute data roots outside the repository; derive the sample identity from PSD SHA-256 and preserve all issue codes.

- [ ] **Step 4: Run the store test to verify it passes**

Run: `node --test tests/psd-samples-store.test.mjs`
Expected: PASS.

- [ ] **Step 5: Commit**

`git commit -am "feat: add local PSD sample store"`

### Task 2: 人工确认与分组/导出规则

**Files:**
- Create: `services/api/psd-samples/workflow.mjs`
- Create: `tests/psd-samples-workflow.test.mjs`
- Modify: `services/api/psd-samples/store.mjs`

**Interfaces:**
- Consumes: `SampleStore` from Task 1.
- Produces: `confirmSample(store, { id, reviewer, partName, bodyPart, maskPath, correctionNote, split, styleId })` and `buildTrainingExport(samples)`.

- [ ] **Step 1: Write failing workflow tests**

Test that a reviewer can replace a candidate mask and confirm it; missing reviewer or mask keeps the item unconfirmed; `pending`, rejected, and `needs_manual_review` samples are excluded; duplicate nonempty `styleId` across splits makes export fail.

- [ ] **Step 2: Run the workflow test to verify it fails**

Run: `node --test tests/psd-samples-workflow.test.mjs`
Expected: FAIL because the workflow module does not exist.

- [ ] **Step 3: Implement confirmation state transitions and export validation**

Allow arbitrary human corrections but require reviewer identity, confirmation time, nonempty part name/body part/mask path; treat missing `styleId` as a one-sample provisional group and reject exports claiming training readiness.

- [ ] **Step 4: Run the workflow test to verify it passes**

Run: `node --test tests/psd-samples-workflow.test.mjs`
Expected: PASS.

- [ ] **Step 5: Commit**

`git commit -am "feat: add PSD review workflow"`

### Task 3: 基准报告和模型启用门槛

**Files:**
- Create: `services/api/psd-samples/benchmark.mjs`
- Create: `tests/psd-samples-benchmark.test.mjs`
- Modify: `contracts/psd-sample-manifest.schema.json`

**Interfaces:**
- Consumes: confirmed samples and an explicit evaluation input `{ dataVersion, metrics, approvals, rollbackVerified, licensesRegistered }`.
- Produces: `buildBenchmarkReport(samples, evaluation)` and `evaluateModelEnablement(report, evaluation)`.

- [ ] **Step 1: Write failing benchmark tests**

Test deterministic count/group reporting and that enablement is refused for no independent test style, missing rollback, missing approvals, or benchmark regression; test a fully specified passing evaluation returns `eligible: true` without enabling anything.

- [ ] **Step 2: Run the benchmark test to verify it fails**

Run: `node --test tests/psd-samples-benchmark.test.mjs`
Expected: FAIL because the benchmark module does not exist.

- [ ] **Step 3: Implement report generation and pure eligibility check**

Keep numeric thresholds caller-supplied and record the complete input version; never mutate model state or access model files.

- [ ] **Step 4: Run the benchmark test to verify it passes**

Run: `node --test tests/psd-samples-benchmark.test.mjs`
Expected: PASS.

- [ ] **Step 5: Commit**

`git commit -am "feat: add benchmark and enablement gates"`

### Task 4: 可调用 CLI、契约文档和任务证据

**Files:**
- Create: `scripts/psd-samples.mjs`
- Create: `tests/psd-samples-cli.test.mjs`
- Modify: `package.json`
- Modify: `docs/02-设计/模型路线与调优方案-v0.1.md`
- Modify: `docs/07-计划/插件实现任务板-v0.1.md`

**Interfaces:**
- Consumes: Task 1–3 public functions.
- Produces: `npm run psd:samples -- <register|confirm|report> ...` with JSON stdout and nonzero errors; preserves marketplace integration as a deferred requirement in the task board.

- [ ] **Step 1: Write failing CLI tests**

Test `register` and `report` against a temporary external data root, machine-readable JSON output, and nonzero exit for invalid command or repository-local data root.

- [ ] **Step 2: Run the CLI test to verify it fails**

Run: `node --test tests/psd-samples-cli.test.mjs`
Expected: FAIL because the CLI script and package command do not exist.

- [ ] **Step 3: Implement the minimal CLI and update documented scope/evidence**

Use explicit command arguments only; never scan the supplied production directory or upload content. Update P-05B to “进行中” with links to the contract, tests and future marketplace dependency.

- [ ] **Step 4: Run all PSD tests and project checks**

Run: `node --test tests/psd-samples-*.test.mjs; npm.cmd run check; npm.cmd run validate:manifest`
Expected: all commands PASS.

- [ ] **Step 5: Commit**

`git commit -am "feat: expose PSD sample benchmark workflow"`

### Task 5: 独立对抗性评审与任务验收

**Files:**
- Create: `reviews/<date>-psd-samples/critic.json`
- Create: `reviews/<date>-psd-samples/report.md`
- Modify: `docs/07-计划/插件实现任务板-v0.1.md`

**Interfaces:**
- Consumes: implementation, tests and the adversarial-review contract.
- Produces: independent review evidence with no unclosed P0/P1; P-05B evidence links.

- [ ] **Step 1: Run independent adversarial review against contracts, data boundary and eligibility behavior**

Use a reviewer who did not implement the feature and validate the review JSON with `scripts/adversarial-review.mjs`.

- [ ] **Step 2: Repair all P0/P1 findings test-first**

For every confirmed issue, add a failing behavioral test before applying the smallest fix.

- [ ] **Step 3: Run final verification**

Run: `node --test tests/psd-samples-*.test.mjs; npm.cmd run check; npm.cmd run validate:manifest; node scripts/adversarial-review.mjs --critic reviews/<date>-psd-samples/critic.json`
Expected: all PASS and review has no open P0/P1.

- [ ] **Step 4: Update the task board and commit**

Mark P-05B “完成” only when the evidence exists; otherwise leave it “待验证” and state the missing evidence.

## Self-Review

- Spec coverage: Task 1 covers local-only auditable registration; Task 2 covers human correction, confirmation, split isolation and no label transfer; Task 3 covers benchmark reporting and no-direct-enable eligibility; Task 4 exposes the workflow while deferring marketplace integration; Task 5 enforces the required independent adversarial gate.
- Type consistency: Task 1 owns `SampleStore`; Task 2 consumes it; Task 3 consumes plain confirmed sample records; Task 4 only calls these public interfaces.
- Review Focus coverage: repository data roots (Task 1), style grouping (Task 2), malformed confirmation (Task 2), unsupported input (Task 1), and enablement under missing evidence (Task 3) each receive an explicit test.
- Proportion: this plan names file boundaries, commands and externally visible interfaces without prescribing internal implementation bodies.

# Git 工作流规则

## 分支

- 任何需求/修复先拉分支：`git checkout -b feat/<name>` 或 `fix/<name>`；
- 禁止在默认分支（main/master）工作区堆未提交改动；
- 分支只承载一个需求；跨需求拆分支。

## 提交

- 提交前必须 `git status` 核对；
- **禁止 `git add .` / `git add -A`**；只添加本需求涉及的文件；
- 提交信息用 Conventional Commits：`feat(scope): 说明`、`fix(scope): 说明`；
- 有 AI 参与时，在提交信息尾部加：
  ```
  AI-Generated: true
  AI-Tool: <工具名>
  ```
- 不提交：token、`.env`、构建产物、`node_modules`、本地临时文件。
- 新增测试代码、测试证据与本地测试产物必须按 `agent/rules/test-files.md` 落位；禁止继续向源码目录新增测试，或把一次性探针、截图、PSD、测量结果及测试日志散放在 `output/` 根目录。

## 合并

- 通过 MR/PR 合并，不直接推默认分支；
- MR 描述写：改了什么、为什么、怎么验证、任务板编号；
- 合并前 CI 必须绿（manifest 校验 + 构建 + 测试 + 材料检查）。

## 禁止

- 不把插件代码提交到平台仓库 `seasonOne`；
- 不把平台代码复制进本仓库；
- 不 force push 共享分支。

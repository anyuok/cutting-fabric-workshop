---
name: project-delivery
description: 一键初始化通用项目目录（docs/spec/src/tests/infra/agent/materials），并从方案书模板生成项目方案书。用于新项目立项、多人+多 Agent 协作、目录规范化、方案书输出、项目落地初始化时。
allowed-tools: Read, Glob, Grep, Write, Edit, Bash
---

# 项目交付初始化（Project Delivery）

## 何时使用

- 新项目立项，需要一次性把目录、文档骨架、Agent 资产建好；
- 已有项目要按统一规范整理目录与文档；
- 需要把“方案书模板”变成一份可填写的项目方案书；
- 团队同时使用 Claude Code、Codex、WorkBuddy，需要 harness 无关的初始化方式。

不适用：一次性脚本、无交付物的小任务。

## 一键命令

```bash
node agent/skills/project-delivery/bootstrap.mjs <目标目录> \
  --name "项目名" \
  --level L2 \
  --stack "技术栈" \
  --owner "项目负责人" \
  --answers agent/skills/project-delivery/templates/answers.example.json
```

常用参数：

| 参数 | 说明 | 默认 |
|---|---|---|
| `<目标目录>` | 初始化位置 | 当前目录 |
| `--name` | 项目名，写入章程/方案书/README | 目标目录名 |
| `--level` | `L1` 轻量 / `L2` 标准 / `L3` 受监管 | `L2` |
| `--stack` | 技术栈（写入方案书） | 空 |
| `--owner` | 项目负责人 | 空 |
| `--answers` | 方案书答案 JSON | 无（生成待填模板） |
| `--date` | 文档日期 | 今天 |
| `--dry-run` | 只打印计划，不写文件 | 否 |
| `--force` | 覆盖已存在文件 | 否 |
| `--no-git` | 不执行 `git init` | 否 |

## 产出

```text
<目标目录>/
├─ README.md
├─ AGENTS.md
├─ .gitignore
├─ docs/
│  ├─ 00-项目级/
│  │  ├─ 项目章程.md
│  │  ├─ 方案书.md
│  │  ├─ 追溯矩阵.csv
│  │  └─ 记录/agent/
│  ├─ 01-需求/
│  ├─ 02-设计/decisions/ADR-template.md
│  ├─ 07-计划/ ... 06-运维/
│  └─ 99-归档/
├─ spec/
├─ src/                         # 代码 + 工具脚本
│  └─ tools/
├─ tests/
├─ infra/
├─ agent/{rules,workflows,skills,templates}/
├─ materials/{meetings,archive,references,assets}/
├─ contracts/        # L2/L3
└─ generated/        # L2/L3
```

每个目录带 `README.md`，说明用途与边界；不建空占位文档。

## 方案书怎么生成

1. 复制 `templates/answers.example.json`，按项目填写；
2. 运行 bootstrap 时传 `--answers`；
3. 生成 `docs/00-项目级/方案书.md`；
4. 未填项会保留为 `【待填】`，评审前必须补齐或进“待决策项”。

答案 JSON 支持的键：

```json
{
  "oneLine": "一句话说明",
  "problem": "核心问题",
  "goals": ["目标 1", "目标 2"],
  "inScope": ["本期做 1"],
  "outScope": ["本期不做 1"],
  "stakeholders": ["发起人 / 项目负责人 / 用户"],
  "options": ["方案 A：...", "方案 B：..."],
  "recommendation": "推荐方案与理由",
  "risks": ["风险 1"],
  "acceptance": ["验收标准 1"],
  "openQuestions": ["待决策 1"]
}
```

数组会渲染成 Markdown 列表；不传答案则生成带 `【待填】` 的草稿。

## 分层裁剪

| 级别 | 适用 | 产出差异 |
|---|---|---|
| L1 轻量 | 小团队、低合规 | 不建 `contracts/`、`generated/`；文档保留骨架 |
| L2 标准 | 常规项目 | 全目录；方案书/需求/设计/计划/测试/发布模板 |
| L3 受监管 | 审计/合规要求 | 在 L2 基础上强调证据链、评审记录、追溯矩阵 |

## 多 Agent 使用

- **Claude Code**：直接调用本 skill，或执行上述命令。
- **Codex / WorkBuddy**：读本目录的 `README.md`，执行同一命令；不依赖 Claude 专有功能。
- 所有产出是普通文件 + Node 脚本，任何 harness 都能读、能改、能校验。

## 初始化后

1. 补全 `docs/00-项目级/项目章程.md` 与 `方案书.md`；
2. 方案评审，冻结范围；
3. 按 `docs/01-需求/` → `02-设计/` → `07-计划/` 推进；
4. 把项目级技能放到 `agent/skills/`，各 harness 目录由同步脚本生成；
5. 每次结项把经验回写到 `templates/`。

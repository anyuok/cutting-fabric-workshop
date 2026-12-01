# 裁片工坊插件 V2

插件短名 `tailoring-clothes`，平台 ID `com.jomall.tailoring-clothes`，版本 `0.1.0`，归属 `platform`。

## 当前状态

| 项 | 值 |
|---|---|
| 初始化模式 | 运行形态已确认 |
| 页面/菜单 | 是 |
| 后端接口 | 是 |
| 生成日期 | 2026-11-27 |
| 技术栈 | 待选（初始化不选框架、不装依赖） |

## 阅读顺序

1. [项目总览](docs/00-项目级/项目总览-v0.1.md)：目标、范围与系统边界。
2. [PRD](docs/01-需求/PRD-v0.1.md) 与 [需求账本](docs/01-需求/requirements.json)：功能、验收与需求状态。
3. [技术架构](docs/02-设计/技术架构文档-v0.1.md)、[业务设计](docs/02-设计/业务设计方案-v0.1.md)、[数据库设计](docs/02-设计/数据库设计方案-v0.1.md)、[工程设计](docs/02-设计/工程设计思路-v0.1.md)。
4. [任务板](docs/07-计划/插件实现任务板-v0.1.md)：任务状态、技术依据与验证证据。
5. [打包与发布](docs/03-工程/打包与发布-v0.1.md)：本地工坊包与平台上架是两条线，当前都不能直接产出可发布制品。

## 契约与事实源

- `contracts/platform/`：平台契约只读快照，禁止手改；
- `manifest.yaml`：平台接缝唯一声明位，仅在运行形态确认后生成；
- `contracts/openapi.yaml`：接口契约，仅后端接口存在时生成；
- `contracts/writeback.schema.json`：回写字段契约，仅启用回写时生效；
- 字段、权限、错误码以契约和平台 schema 为准，其余文档只引用、不重复定义。

## 常用命令

```bash
npm install          # 只安装校验脚本依赖（ajv、js-yaml），不代表业务技术栈
node scripts/check-project.mjs
node scripts/sync-agent-assets.mjs --check
node scripts/validate-manifest.mjs
node scripts/check-release-materials.mjs --allow-todo
```

初始化阶段不选择技术栈、不安装依赖、不生成业务代码。需求和技术选型稳定后再落地 `services/`。

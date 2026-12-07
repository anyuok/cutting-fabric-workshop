# ADR-0002：Electron 作为第三条本机桌面交付线（无模型）

- **Status**: Accepted（用户 2026-12-07 确认：第三条线 + 无模型；2026-12-07 追加确认目标机零 Python）
- **Date**: 2026-12-07
- **Deciders**: 用户
- **Affects**: `desktop/electron/`、`docs/03-工程/打包与发布-v0.1.md`、本地工坊启动方式；**不**改 `manifest.yaml` / `contracts/` / 平台上架线
- **Supersedes**: 无

## Context

1. 现有本地工坊由 `src/plugin-service/launch.py` 起 Flask，静态页来自 `src/plugin-web/app`，默认 `http://127.0.0.1:8765/`。
2. PyInstaller 目录包与平台 JAR/前端制品是既有两条交付线；`TODO:Q10` 仍 open，Q24 要求两条线保持现状。
3. 用户需要「电脑自己跑本地服务」的桌面应用形态，并确认首版无模型、所有服务走本机；分发对象电脑不希望再装 Python。

## Decision

我们决定：新增 **Electron 第三条本机交付线**。Electron 主进程仅负责启停本机服务、探活与窗口加载 `http://127.0.0.1:<port>/`。正式包通过 `tools/build_backend_no_model.py` 打出无模型后端 onedir，随 Electron `extraResources` 分发；打包态默认启动内置 exe，**目标机无需 Python**。不替代含模型的 PyInstaller 工坊脚本，不改平台契约。

## Alternatives

| 方案 | 否决原因 |
|---|---|
| 用 Electron 替换 PyInstaller 为唯一本机包 | 与 Q24「两条线保持现状」冲突；含模型 PyInstaller 修复另立任务 |
| 把裁片逻辑迁到 Node | 改动面过大，且与现有 `plugin-service` 事实源重复 |
| 首版捆绑模型权重 | 权重不在仓库、许可未确认；与无模型首版目标不符 |
| 目标机继续依赖本机 Python | 用户否决；已用内置无模型后端关闭 |

## Consequences

- 正向：本机桌面入口与平台插件解耦；分发包开箱可用（无模型能力）。
- 负向 / 代价：构建机需 Python + PyInstaller；目录包体积增大（内置后端）。
- 需要迁移的既有内容：无业务迁移；`desktop/electron` 与无模型后端脚本新增。

## Follow-up

- [x] 更新打包文档第三条线说明
- [x] 登记任务板 P-17；Q42 关闭（内置后端）
- [x] 独立对抗性评审首轮通过；内置后端追加证据见 `reviews/2026-12-07-electron-desktop/pack-bundled-backend.json`

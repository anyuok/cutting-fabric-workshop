# scripts

初始化器复制的校验脚本目录，不要手改脚本逻辑；需要调整时回模板仓库修改。

| 脚本 | 用途 |
|---|---|
| `check-project.mjs` | 项目结构自检 |
| `sync-agent-assets.mjs` | 同步/校验 `agent/skills` 到各 harness 目录 |
| `validate-manifest.mjs` | 校验 `manifest.yaml` |
| `check-release-materials.mjs` | 校验十项发布材料 |
| `tenant-boundary.mjs` | 双租户越权冒烟 |
| `lib/` | 脚本共用工具 |

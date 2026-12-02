# 测试文件落位规则

## 新增测试的指定目录

- 服务端新增测试放在 `output/tests/plugin-service/`；
- 前端新增测试放在 `output/tests/plugin-web/`；
- 仓库级校验、临时集成测试放在 `output/tests/project/`；
- `output/tests/` 整体由 `.gitignore` 排除，不纳入 Git 监控。

测试只引用可公开、可复现的最小夹具。测试所需夹具放在对应测试目录下的 `fixtures/`；不得引用个人目录、生产数据、用户上传文件或未登记的本地路径。已有且已被 Git 跟踪的历史测试保留原位；除非任务明确要求迁移，不得批量删除或改写。

## 必须提交的评审与验收证据

- 独立对抗性评审的 finding、响应和最终报告放在 `reviews/<date>-<topic>/`；
- 任务板只引用稳定的报告、命令和测试名称，不复制测试输出全文；
- 支撑任务完成判定的证据不得放进被忽略目录。

## 不提交的测试产物

一次性探针、临时复现脚本、调试截图、局部裁剪图、PSD 往返文件、测量 JSON/JSONL、测试日志和临时压缩包统一放在 `output/tests/artifacts/`。该目录由 `.gitignore` 排除，不得作为任务完成或评审 PASS 的唯一证据。

按内容使用固定子目录：

| 子目录 | 内容 |
|---|---|
| `artifacts/scripts/` | 一次性 `.py`、`.ps1` 等探针和复现脚本 |
| `artifacts/data/` | 临时 `.json`、`.jsonl`、无扩展名测量数据 |
| `artifacts/images/` | `.png` 等调试图、截图和裁剪图 |
| `artifacts/documents/` | 本地测试报告、过程说明和临时 Markdown |
| `artifacts/logs/` | `.log`、`.txt` 等命令与测试输出 |
| `artifacts/artifacts/` | `.psd`、`.zip` 等二进制测试制品 |

不得使用 `git add -f` 强制提交 `output/tests/` 中的文件。确需将测试纳入仓库时，必须先取得人工明确批准，再单独调整目录与忽略规则。

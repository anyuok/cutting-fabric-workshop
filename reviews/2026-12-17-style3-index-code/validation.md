# 款式3 单件裁片索引越界修复验收

## 根因与变更

用户当前 Electron 后端由主研发仓库 `src/plugin-service/launch.py` 加载，工作树含未提交的尖臂实验代码。独立测试项目 与主仓库 HEAD 都是 `d6d95c6`，前者工作树干净。已提交的 `curve_fit.py:1307` 也有同一错误，因此与尖臂实验增量无关。

`reinforce_corner_anchors` 的 Stage A0 遍历当前路径长度 `n`，却沿用前一阶段的 `_n` 取下一节点。两份原稿均在同一行失败。[修前堆栈及现场](../../output/tests/artifacts/logs/style3-index-context.log)记录 2XL 图层 2 岛 9 当前 45、旧 48，3XL 图层 2 岛 4 当前 40、旧 46。只把该行 `%_n` 改为 `%n`，[一行补丁](../../output/tests/documents/replies/style3-index-one-line.patch)可独立反向检查。其他未提交几何及并行局部印源码原样保留。[方案独立裁决](../2026-12-17-style3-index-plan/judge.md)通过，P-09 F-01 原 BLOCK 未解除。

## 实际入口与成品

两份只读原稿各走隔离 `GARMENT_DATA_DIR` 下的 Flask `POST /api/psd/import`（预览导入）→ `POST /api/psd`，并用 P-15 `verify_output` 回读。两份又分别经 `batch_cut.process_one` 无预览共用链路及成品回读。HTTP 与 batch 各自 PSD 字节相同，没有跳片。复现脚本为 [style3_roundtrip.py](../../output/tests/artifacts/scripts/style3_roundtrip.py)。

|原稿|HTTP|批量|PSD SHA-256|载体/闭环/锚点/非零柄侧|
|---|---|---|---|---|
|2XL|[日志](../../output/tests/artifacts/logs/style3-2XL-http.log)|[日志](../../output/tests/artifacts/logs/style3-2XL-batch.log)|`a23adf12344c2e4a443e62ee32074bdd776bb0290cd6cb05b9fd63f9edc64f3c`|36 / 46 / 2329 / 10|
|3XL|[日志](../../output/tests/artifacts/logs/style3-3XL-http.log)|[日志](../../output/tests/artifacts/logs/style3-3XL-batch.log)|`953172e3710d76672cd3553df6ed7d22aed564b40f7d9735cf1d408c48f0b944`|36 / 46 / 2304 / 20|

[独立 psd-tools 回读](../../output/tests/artifacts/logs/style3-vector-audit.log)确认所有载体都有合法矢量蒙版闭环，锚点和柄坐标有限。2XL 源层为 26 片 L2 + 10 片 L30，3XL 为 26 片 L2 + 10 片 L26。PSD 路径资源及完整前后控制柄与导出预期由 P-15 逐点核对。[2XL 成品](../../output/tests/artifacts/artifacts/style3-2XL-http.psd) · [3XL 成品](../../output/tests/artifacts/artifacts/style3-3XL-http.psd)。

## 回归及既有路径

合成反例在修前稳定触发短环越界，也通过真实 Stage A0 运行时跟踪捕获旧短模数连接错误边。修前 [日志](../../output/tests/artifacts/logs/style3-index-trace-before.log) 1/2 失败，修后 [日志](../../output/tests/artifacts/logs/style3-index-trace-after.log) 2/2 通过。[角点保护](../../output/tests/artifacts/logs/style3-index-corner-guard.log) 3/3 通过。测试位于 [test_style3_corner_index.py](../../output/tests/plugin-service/test_style3_corner_index.py)。

在独立干净的 `d6d95c6` 上只应用一行修复，从款式2原稿走 `process_one`，PSD SHA-256 为 `a44930e965cf8ae47ca30406ee08db5dcabe9291fbc21a6786a6bde96e386436`，与既有 psalpha PSD **字节一致**，因此 20 片路径和控制柄无差异。[隔离复现](../../output/tests/artifacts/scripts/style2_psalpha_baseline.py)及[日志](../../output/tests/artifacts/logs/style2-psalpha-indexfix.log)。

最终受影响范围回归 [日志](../../output/tests/artifacts/logs/style3-final-tests.log)为 25 项通过，0 失败、0 错误、0 跳过。[代码独立裁决](judge.md)另见。该阶段验证时尚未提交或推送。当前后端 `debug=False`，已加载旧模块，需重启 Electron 后端或应用才可让用户界面生效。测试项目未修改，若从它启动也需先取得相同源码修复。

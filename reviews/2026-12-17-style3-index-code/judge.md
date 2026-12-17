# 款式3 索引越界修复：独立代码裁决

**结论：PASS（限本次单行修复及其验证范围）。** `critic.json` 无 finding，`report.md` 门禁 PASS；本裁决不覆盖工作树其他历史几何改动，不解除 P-09 F-01 BLOCK。

依据：`curve_fit.py:1307` 的 Stage A0 用当前节点数 `n` 构造并遍历 `_arr`，修复只将闭环索引由旧 `_n` 改为 `n`。修前两份款式3原稿均在该行越界；`_n>n` 与 `_n<n` 反例修前失败、修后通过。两份原稿分别经实际 HTTP 导入导出与批量 `process_one`，各生成 36 片且同尺寸两入口 PSD 哈希一致；独立回读各 36 载体、46 闭环，锚点、前后控制柄及源层映射有效。款式2在干净 psalpha 基线仅应用本补丁重生成，与既有成品逐字节一致。最终受影响回归 25/25 通过。

证据：[单行补丁](../../output/tests/documents/replies/style3-index-one-line.patch)、[失败与修后跟踪](../../output/tests/artifacts/logs/style3-index-trace-before.log)、[验收汇总](validation.md)、[Critic findings](findings.md)、[门禁报告](report.md)。

限制：修前 HTTP 响应未单独留存，根因由真实原稿的直接 `read_regions` 堆栈复现；修后 HTTP 和批量入口均已实跑。用户运行中的旧后端需重启才会加载新源码；独立测试项目仍未修改。无 Git 提交或发布。

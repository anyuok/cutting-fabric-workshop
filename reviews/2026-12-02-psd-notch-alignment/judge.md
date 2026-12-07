# 独立裁决 · 2026-12-02-psd-notch-alignment

- 角色：Judge
- 身份：`judge:independent-psd-notch-alignment`
- 裁决：**PASS**
- 阻塞项：无

## 逐项裁决

### F-01 · fixed

证据充分。当前实现于 `src/plugin-service/app/psd_import.py:351-361` 生成桥接新增像素的 `skipped` 掩膜，并把它同时用于 `_pull_anchors_to_white_alpha` 的 Stage 2 和 `reinforce_corner_anchors` 的输入。这正面关闭了 Critic 复现的“角点补强重新插入缺口底部锚点”路径。

独立复跑结果：

- 水平与斜边定向回归：`Ran 2 tests in 0.049s`，`OK`；斜边用例与 F-01 原失败输入相同。
- `tests.test_pattern_notches`、`tests.test_auto_psd`、`tests.test_psd_contour_regression`、`tests.test_psd_source_export`：`Ran 57 tests in 66.065s`，`OK`。
- `git diff --check -- src/plugin-service/app/psd_import.py`：退出码 0。

Critic 的 `verifiedBy` 与其独立身份一致，且不同于 Proposer 身份。因此接受 `fixed`。

### F-02 · false_positive

证据充分。`agent/rules/test-files.md:5-8` 明确要求新增服务端测试放在 `output/tests/plugin-service/`，同时规定整个 `output/tests/` 不纳入 Git；第 33 行禁止 `git add -f`，只有取得人工明确批准后才能调整落位和忽略规则。F-02 原先把这一强制忽略状态本身判为缺陷并要求迁入 tracked tests，判定前提与仓库硬规则冲突。

被忽略测试不会进入常规 CI 是该落位规则的既定后果，但本轮可复现输入、命令、测试名和结果已写入 `critic.json` 与 `report.md`；评审 PASS 不以忽略目录中的一次性产物作为唯一书面证据。因此接受 `false_positive`。

## 门禁裁决

当前 findings 中无未关闭 P0/P1。对当前 `critic.json` 与 `proposer.json` 运行门禁脚本返回 `PASS`，故允许本评审门禁 **PASS**。

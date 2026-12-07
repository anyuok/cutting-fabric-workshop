# 对抗性评审报告 · 2026-12-03-exclude-small-notches-r1

- 范围：当前未提交 diff：排除小缺口；仅直接相关实现、测试和任务板
- 结论：**BLOCK**（2 条 P0/P1 未关闭）
- 统计：P0 0 · P1 2 · P2 0 · P3 0

## 阻塞项

| ID | 级别 | 位置 | 问题 | 证据 | 建议 |
| --- | --- | --- | --- | --- | --- |
| F-02 | P1 | docs/07-计划/插件实现任务板-v0.1.md:59 | 决定哪些小缺口可删除、如何与必须保留的尖角和窄凸出区分的 Q14 仍为 open，代码却已用裁片名称将一类受保护几何强制改写，违反开放且阻塞规则不得开工的仓库门禁，并存在误删真实结构的兼容风险。 | 任务板第 59 行明确写明 Q14 状态 open 且缺少区分样例；psd_import.py 第 359-362 行仅凭名称含“帽/袖/hood/sleeve”启用开关，第 410、417、437 行把它用于生产路径；curve_fit.py 第 657-669 行专门找出原 auto-tip guard 会保护的区域，第 708-709 行将其送入 forced_folds，而第 253-264 行在 forced 情况下绕过 protected_tips 与原有长边/尺寸判据。现有反例测试第 107-131 行均调用默认 bridge_part_notches=False，没有证明启用后的帽/袖真尖角、波浪边、窄凸片仍保留。 | 先由业务关闭 Q14，给出应删除与必须保留的代表样例及可测判据；在此之前不要将名称启用策略视为可完成实现。裁定后用同一生产开关补齐正反例。 |
| F-01 | P1 | src/plugin-service/tests/test_pattern_notches.py:103 | 新增主回归用例没有启用本次新增的 bridge_part_notches 分支，因此即使删除本次 _protected_notch_boxes/forced_folds 接线，该用例仍只验证旧的默认路径，不能证明 hood/sleeve 生产修复生效。 | 第 103 行调用 mask_paths(mask,1.)，bridge_part_notches 使用第 695 行默认值 False；仓库 rg 结果显示 bridge_part_notches=True 的生产值只在 psd_import.py 第 417、437 行间接传入，新增测试中没有任何调用设置该参数，也没有测试 _part_bridges_notches/read_regions 对该缺口的最终路径。第 96、101 行直接验证的 _bridge_small_edge_notches(binary) 本次 diff 未修改。 | 让主用例显式调用 mask_paths(..., bridge_part_notches=True)，同时断言 False 仍复现缺口墙、True 才顺过；另覆盖 _part_bridges_notches 到 read_regions 的生产接线。 |

## 全部条目

| ID | 级别 | 状态 | 位置 | 问题 | 回应 |
| --- | --- | --- | --- | --- | --- |
| F-02 | P1 | open | docs/07-计划/插件实现任务板-v0.1.md:59 | 决定哪些小缺口可删除、如何与必须保留的尖角和窄凸出区分的 Q14 仍为 open，代码却已用裁片名称将一类受保护几何强制改写，违反开放且阻塞规则不得开工的仓库门禁，并存在误删真实结构的兼容风险。 | - |
| F-01 | P1 | open | src/plugin-service/tests/test_pattern_notches.py:103 | 新增主回归用例没有启用本次新增的 bridge_part_notches 分支，因此即使删除本次 _protected_notch_boxes/forced_folds 接线，该用例仍只验证旧的默认路径，不能证明 hood/sleeve 生产修复生效。 | - |

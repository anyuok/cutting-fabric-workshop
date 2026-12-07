# 对抗性评审报告 · 2026-12-02-psd-notch-alignment

- 范围：2026-12-02 PSD 小缺口跨越与贴边偏移修复；只审查当前 psd_import.py diff、相关实现、契约与可复现测试输出，不采信提议者自述或自评。
- 结论：**PASS**（无未关闭的 P0/P1）
- 统计：P0 0 · P1 1 · P2 1 · P3 0

## 阻塞项

无。

## 全部条目

| ID | 级别 | 状态 | 位置 | 问题 | 回应 |
| --- | --- | --- | --- | --- | --- |
| F-01 | P1 | fixed（已复核） | src/plugin-service/app/psd_import.py:359 | _fit_pattern_paths 只让 _pull_anchors_to_white_alpha 的 Stage 2 跳过桥接区，随后仍把原始 white 交给 reinforce_corner_anchors；斜边或曲边上的孤立小缺口会被角点补强重新识别为需贴边的角袋，并在缺口底部加入钢笔点，核心修复不成立。 | 接受并修复。将 bridge 新增像素形成的 skipped 掩膜继续传递到角点补强输入，只在 reinforce_corner_anchors 的 white mask 中填充桥接 pocket；pull/prune 仍使用原始 white。斜边复现由 max=5.0 失败变为通过，水平与斜边 2 项、既有四模块 57 项均通过。 |
| F-02 | P2 | false_positive（已复核） | output/tests/plugin-service/test_bridged_target_consistency.py:16 | 本次唯一直接覆盖 _fit_pattern_paths 的新回归测试位于被 Git 忽略的 output/tests，既不受版本控制也不在当前 diff 中；提交代码后 CI 不会拥有该测试，无法防止缺口跨越行为再次退化。 | 按 agent/rules/test-files.md 保持新增服务端测试位于被忽略的 output/tests/plugin-service，不使用 git add -f；可复现输入、命令、测试名和两轮结果由本评审目录的 critic.json/report.md 稳定记录。Critic 第 2 轮判定原 finding 为 false_positive。 |

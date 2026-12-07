# 独立 Judge 报告：PSD 缺口与复杂线路修复（r3）

## 结论

**PASS**。未发现开放的 P0/P1；可进入用户 Photoshop 人工回归。P-09（用户确认两份 PSD 的最终视觉结果）仍保持待确认，不把自动门禁当作人工验收替代。

## 审查范围

- 对照 proposer 提案、独立 Critic 报告、当前 `git diff` 审查 `curve_fit.py`、`psd_import.py` 及回归测试。
- 核对 8831 5XL 缺口桥接、8831 XS 真尖点保留、8010 4XL merged-nest 不再统一内缩，以及显式 `protected_tips` 语义。

## 证据判断

1. `_real_tip_apexes` 的 crop-touch guard 与 pocket 局部 `convex`/`opening_fraction` 规则只使用当前 pocket 的局部信息；没有跨 pocket 的形状传播。该规则覆盖了 8831 5XL 两个误识别缺口，同时保留 XS 已知五个真尖点。
2. `_bridge_small_edge_notches` 对显式 `protected_tips` 保持权威，四方向回归覆盖，形状启发式不能覆盖显式保护。
3. `_fit_pattern_paths` 取消 merged-nest 的统一 1px erosion，并让白色 Alpha refinement 跳过桥接像素，目标仍是原始 Alpha 边界，针对 8010 复杂曲线/V 角偏移的修复方向与用户问题一致。
4. Critic 独立报告为 PASS，`p0=[]`、`p1=[]`，并确认未改接口、契约或原始 PSD。
5. 已记录的可复现证据为 PSD 门禁 `57/57`、真实反馈回归 `7/7`；8831 路径 `10/10`、8010 路径 `28/28`。8010 Chamfer 数据仅作为取消 erosion 的支持证据，未被宣称为全片段零偏差。

## 限制与后续

- 当前 Judge 环境无法重新运行 cv2 门禁；以上结果依据 proposer 的命令输出、产物及 Critic 交叉核对。
- Photoshop 人工回归由用户执行；若仍发现偏差，应以新截图/PSD 作为下一轮样本，不扩大本轮验收范围。

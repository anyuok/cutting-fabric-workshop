# 独立 Critic 报告：PSD 缺口与复杂线路修复（r3）

结论：**PASS（无未关闭的 P0/P1）**。

## 审查范围

- `src/plugin-service/app/curve_fit.py`：crop-touch guard、局部 convex/opening_fraction 判定、显式 `protected_tips` 语义及小缺口桥接。
- `src/plugin-service/app/psd_import.py`：merged-nest 路径拟合不再做统一 1px erosion，并保留对 bridged 像素的 refinement 保护。
- `output/tests/plugin-service/test_real_feedback_geometry.py`、proposer 证据及 PSD 相关门禁结果。

## 对抗性检查

1. **Crop guard**：仅排除触及当前二值裁剪边界的 close-component，避免把裁剪产生的人工空边当成内部尖点证据；不会改写显式传入的 `protected_tips`。
2. **局部启发式**：判定只使用同一 pocket 的面积/填充率、最近尖角转向和四侧局部实心比例，不传播远处 pocket 的语义，因而不会出现“一个缺口改变另一个缺口”的非局部副作用。低填充凸角或开口侧比例超过阈值时跳过保护，8831 5XL 两个目标缺口可桥接； concave/受保护尖点仍保留。
3. **显式保护优先级**：`_bridge_small_edge_notches(..., protected_tips=...)` 对 25px 内 pocket 始终跳过填充，未被形状启发式覆盖；该语义有回归测试覆盖。
4. **复杂线路偏移**：merged-nest 直接拟合 bridged alpha，并让白色 Alpha refinement 跳过桥接像素；删除统一内缩，避免 8010 目标曲线及 V 角整体向内偏移。
5. **范围与数据安全**：未发现接口、契约、原始 PSD 覆盖或无关前端变更。

## 证据核对

- proposer 记录的 PSD 门禁：`57/57 OK`。
- 新增真实反馈几何回归：`7/7 OK`，包括 8831 5XL 两个 pocket 完整桥接、8831 XS 五个真实尖点保留及目标锚点贴合。
- 路径数量保持：8831 `10/10`，8010 `28/28`；证据中的 8010 指标仅用于确认取消 erosion，不宣称全部片段达到零偏差。

当前 Python 运行时缺少 `cv2`，本次 Critic 环境未重复执行门禁；以上结果按 proposer 提供的可复现命令和产物核对。该环境限制不构成代码阻断。

## 风险与剩余验收

- 启发式阈值仍属于针对真实样本的局部规则，后续新增版型应继续补充样本回归。
- Photoshop 人工回归（P-09）仍待用户确认；它是交付验收，不是当前代码合并阻断。

未发现需要标记为 P0/P1 的问题。

# 8831/8010 真实反馈第二轮修复提议

## 范围

- 8831 5XL：小缺口应直线跨过，不能保留 U 形绕点。
- 8010 XS 合并拼版：路径跟随已制作数据的 Alpha 内侧 1px 边界。
- 不改接口、前端、契约、导出格式，不覆盖外部生产文件。

## 根因与实现

1. `_real_tip_apexes` 只看邻近角点数量，没有判断最近角是凸角还是凹角，导致收口梯形缺口被当作真尖角保护。新增有向轮廓与转角叉积判断，凹角不再进入 protected tips。
2. 8010 的 28 片来自同一 merged-nest 图层；只在该分支把桥接结果用 3×3 椭圆核内收 1px，并让 pull/prune/reinforce 使用同一目标。内收候选只有在外轮廓数和孔洞数均与桥接结果一致时才采用，否则回退到桥接结果，避免切断 1–2px 窄连接或吞掉近边孔洞。普通单片保持原边界，避免 8831 及既有样本整体偏移。

## 验证要求

- `output/tests/plugin-service/test_real_feedback_geometry.py`：4 项通过（含窄连接和近边孔洞拓扑回归）。
- `output/tests/plugin-service/test_bridged_target_consistency.py`：2 项通过。
- `tests.test_pattern_notches tests.test_auto_psd tests.test_psd_contour_regression tests.test_psd_source_export`：57 项通过。
- 8831 真实图右帽两个 U 形绕点消失；8010 目标片路径位于 Alpha 内侧 1px。
- 最终真实对比产物：`output/tests/artifacts/images/8831-5XL-scoped-fix-red-reference-green.json`、`output/tests/artifacts/images/8010-XS-topology-guard-red-reference-green.json`；均保持自动/参考路径数量一致。
- Critic 必须检查尖角方向符号、孔洞/窄片、merged-nest 全局影响及测试是否能杀死两个改动；未关闭 P0/P1 阻断 Judge PASS。

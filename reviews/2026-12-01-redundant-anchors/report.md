# 对抗性评审报告 · 2026-12-01-redundant-anchors-critic-fast

- 范围：Working-tree changes to src/plugin-service/app/psd_import.py and src/plugin-service/tests/test_psd_contour_regression.py for redundant-anchor pruning, relaxed paper gate, and smartobject fallback.
- 结论：**PASS**（无未关闭的 P0/P1）
- 统计：P0 0 · P1 1 · P2 0 · P3 1

## 阻塞项

无。

## 全部条目

| ID | 级别 | 状态 | 位置 | 问题 | 回应 |
| --- | --- | --- | --- | --- | --- |
| CRITIC-FAST-001 | P1 | fixed（已复核） | src/plugin-service/app/psd_import.py:299 | RDP measures perpendicular distance to the infinite chord line rather than distance to the chord segment. Interior points whose projection lies beyond the chord endpoint can therefore have deviation <= tolerance even though they are arbitrarily far from the replacement segment; line 307 then drops them. A simple, non-self-intersecting 0.5px-wide, 200px-long protrusion is erased and the resulting outline is 100.001px away from the original. Supplying the production-style white mask does not rescue it because the shortcut chord lies on/inside the same white boundary. | 接受，属真实 P1 缺陷，已修复。根因：_prune_redundant_anchors 的 RDP 用 abs(cross(chord,relative))/length 量到的是「无限延长直线」的垂距，out-and-back 细长凸出的点投影落在弦端点之外时垂距很小却被判定为可删。修复：src/plugin-service/app/psd_import.py 的 rdp() 改为对投影 t 做 np.clip(...,0.,1.) 后计算到「线段」的距离 deviation=norm(relative - t[:,None]*chord)。新增回归 test_out_and_back_narrow_protrusion_is_not_erased（src/plugin-service/tests/test_psd_contour_regression.py），断言原始点到最终折线最大距离 <=1.0 且 200px 凸出尖端保留。复现脚本 output/repro-rdp-segment-bug-2026-12-01.py 修复前 narrow_protrusion: kept=4 / max=100.001px，修复后 kept=5 / max=0.500px、out_and_back_slit=0.400px。修复后 4 项 RedundantAnchorPruningTests 全绿，并已重跑 54+1 项单测、validate-polish、measure-smoothness 与全量 51 文件重跑。 |
| CRITIC-FAST-002 | P3 | fixed（已复核） | src/plugin-service/tests/test_psd_contour_regression.py:539 | The three new regression tests do not exercise a simple long narrow protrusion / collinear out-and-back run, so CRITIC-FAST-001 is not falsified by the added suite. test_real_corner_and_curved_arc_are_kept uses a 5px sinusoidal arc and a four-point V; test_xs_export_prunes_sibling_knots_without_adding_stairs only aggregates anchors, gaps and stair counts for one external PSD and is guarded by skipUnless. | 接受 P3。已补 hermetic 回归 test_out_and_back_narrow_protrusion_is_not_erased，直接对 200px 细长凸出断言 max original-point-to-kept-polyline <=1.0，正是该 finding 要求的退化几何；它不依赖外部 PSD、不受 skipUnless 影响。XS 聚合回归的 @unittest.skipUnless 保留（本机 SOURCE_XS.is_file() 为 True，实际启用），另由 output/verify-exported-psd-2026-12-01.py 对四份真实 工具制作 PSD 回读验证 0 重复锚点 / 0 直边台阶，形成外部文件级覆盖。 |

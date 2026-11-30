# 对抗性评审报告 · 2026-11-30-line-smoothness

- 范围：curve_fit._simplify 的未闭合二次简化，以及 test_bag_straight_edge_does_not_keep_raster_stair_anchors
- 结论：**PASS**（无未关闭的 P0/P1）
- 统计：P0 0 · P1 1 · P2 1 · P3 0

## 阻塞项

无。

## 全部条目

| ID | 级别 | 状态 | 位置 | 问题 | 回应 |
| --- | --- | --- | --- | --- | --- |
| F-01 | P1 | fixed（已复核） | src/plugin-service/app/curve_fit.py:251 | 未闭合的 _simplify 用 max_err=1.0 把凸出落在 (0.85, 1.0] 的浅弧收成一条弦，绕过 _span_segments 的 bulge<=0.85 直边门，而且这条失败路径不再做 _segment_escapes。 | 第 3 轮。用 src/plugin-service/.venv/Scripts/python.exe 重跑探针：mask[30:70, 10:400]=255，x=linspace(40,360,500)，y=27.2+0.4*sin(linspace(0,π,500))。原始端点 (40.0, 27.2) 与 (360.0, 27.2) 的弦 _segment_escapes(max_out=1) 为 True，bulge=0.3999980181613232，arc=320.00123369290793，chord_len=320.0。_span_segments(span, outside, 1, closed=False) 返回 1 段，端点 (37.0, 30.0) 与 (357.0, 30.0)，手柄与锚点重合，该弦 _segment_escapes(max_out=1) 为 False，不再是原端点弦。同形抛物线 600 点、outside=None、max_out=1、closed=False：s=0.86 全段 bulge=0.8599976031281966，2 段；s=1.0 全段 bulge=0.9999972129397632，2 段。(0.85, 1.0] 仍多于 1 段。curve_fit.py:252-264 在单段 fallback 仍 escapes 时把端点投影进 outside<=max_out-1e-3，再测 _segment_escapes，不过才返回。tests.test_pattern_notches tests.test_auto_psd：24 tests OK，退出码 0。tests.test_psd_contour_regression：4 tests OK，退出码 0；默认 2XL.psd 存在，未跳过。第 2 轮 open 的逃逸复现不再成立。 |
| F-02 | P2 | fixed（已复核） | src/plugin-service/tests/test_psd_contour_regression.py:103 | 底边已改成按 y≥690 取整段，但真实左外弧仍用 anchors[1:8] 写死下标。这 7 个点只是角点 0 到角点 9 之间左外弧的中间段，丢掉下标 8 和最左角点 9；路径不少于 8 个锚点时 len==7 必然成立，拉直被丢掉的弧段也不会让这条断言失败。 | 第 4 轮。左外弧不再写死 anchors[1:8]。test_psd_contour_regression.py:103-119 按转折 <0.5 取角点，并取包含全片最左点的相邻角点整段。默认 2XL.psd、袋-2XL、43 个锚点：弧段下标 [0,1,2,3,4,5,6,7,8,9]，端点 (268.36259723765676, 152.88718194911186) 与 (18.1857437688522, 585.0024003840614)，包含最左点下标 9，两端 turn 0.12892245837372918 与 0.014424756446436593，整段 bulge=25.141028201596164，连续。下标 8 和最左角点 9 都在内。上一轮丢失这两点的原因不再成立。 |

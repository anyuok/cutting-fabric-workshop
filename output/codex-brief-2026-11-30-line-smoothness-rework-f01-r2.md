F-01 仍是 open。不要宣称 P1 已关闭，不要 `git add`，不要改任务状态。

第 2 轮已经承认这两点成立，不要再改回去：

- 未闭合 `_simplify` 用 `max_err=.85`，并且相对原始 span 采样。
- 弓高 0.86 与 1.0 的抛物线都是 2 段，不再收成一条弦。

还差这一条。`_span_segments` 在 `bulge<=0.85` 时会调用 `_segment_escapes`。返回 True 时没有采用那条弦，但下一行 `_chord_segments(_simplify(span, False), False)` 里的 `_polyline_keep(max_err=.85)` 又只留下两个端点，等于同一条会逃出的弦。

探针：在 `src/plugin-service` 用 `.venv\Scripts\python.exe`。实心矩形 `mask[30:70, 10:400]=255`。span 为 `x=np.linspace(40,360,500)`，`y=27.2+0.4*np.sin(np.linspace(0,np.pi,500))`。整段 bulge 约 0.40，`_segment_escapes` 为 True，当前 `_span_segments(span, outside, 1., closed=False)` 仍返回 1 段，且该弦仍然 escapes。

要求：

- escapes 为 True 时，不要再把整段收成这条会逃出的端点弦。
- 先补一条会失败的检查钉住这个探针，再改拟合。通过时该结果不再 escapes；可以是多于一段，但不能是同一条逃出弦。
- `test_shallow_parabola_above_straight_gate_keeps_multiple_segments` 保持弓高 0.9 必须多于一段。
- `test_bag_straight_edge_does_not_keep_raster_stair_anchors` 的 `<=3` 不要放宽。
- 只改拟合和对应测试。不改 `contracts/`、`manifest.yaml`、`docs/01-需求/`，不实现效果图裁剪。

跑完把退出码写进回复：

`.venv\Scripts\python.exe -m unittest tests.test_pattern_notches tests.test_auto_psd`
`.venv\Scripts\python.exe -m unittest tests.test_psd_contour_regression`

修不好就写还差什么。

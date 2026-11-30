独立 Critic 未关闭 P1，退回重做。不要把任务标成完成，不要 `git add`。

只处理 `reviews/2026-11-30-line-smoothness/critic.json` 里的 F-01。F-02 是 P2，可以顺手收紧同一条真实直边检查，但不要扩到缝份、布纹、刀口、效果图。

F-01：`_simplify` 在未闭合时用 `_polyline_keep(poly, max_err=1., max_turn=0.999)`。现有直边门是 `_span_segments` 的 `bulge<=0.85`。Critic 用抛物线复现：凸出 0.86 和 1.0 时，当前代码收成 1 条弦，HEAD 仍是 2 段。任务书禁止放宽现有像素阈值。

要求：

- 未闭合二次简化的允许凸出不要高于 0.85。
- 整段收成弦之前仍走 `_segment_escapes`。
- 补一条凸出在 (0.85, 1.0] 的抛物线检查，改完必须失败于“被收成一条弦”，通过时保持多于一段。
- 真实 `2XL.psd` 上原先 22 个台阶锚点的直边，仍不能沿像素台阶排列。不要放宽 `test_bag_straight_edge_does_not_keep_raster_stair_anchors` 的点数上限来变绿。
- 解释器只用 `src/plugin-service\.venv\Scripts\python.exe`，直接执行，不要套 `powershell -Command`，不要安装依赖。

跑完这两条，把退出码写进回复：

`.venv\Scripts\python.exe -m unittest tests.test_pattern_notches tests.test_auto_psd`
`.venv\Scripts\python.exe -m unittest tests.test_psd_contour_regression`

修不好就写还差什么。不要说方向问题已解决，不要说 P1 已关闭。

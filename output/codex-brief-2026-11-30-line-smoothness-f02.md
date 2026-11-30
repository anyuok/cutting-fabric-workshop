继续 F-02。不要把任务标成完成，不要 `git add`，不要改 `reviews/` 里的 Critic 状态。F-01 已是 `fixed`，不要把它改回 open，也不要重开 `max_err`。

仓库 `e:\Nine_Cats\tailoring-clothes-plugin-v2`。解释器只用 `src\plugin-service\.venv\Scripts\python.exe`，在 `src\plugin-service` 下直接执行，不要套 `powershell -Command`，不要安装依赖。真实 PSD 用 `tests/test_psd_contour_regression.py` 里的 `DEFAULT_2XL`。文件不在就停下来问路径。

## 要修的检查

`test_bag_straight_edge_does_not_keep_raster_stair_anchors` 现在只数 `袋-2XL` 在 `x∈[480,920]`、`y∈[705,720]` 里的锚点，并要求 `<=3`。Critic 用同一条底边放到 `x∈[0,1100]`、`y∈[690,740]` 看到 6 个点，对端点弦的 bulge 约 4.92。`x≈474` 的点在框外，断言看不见。点数上限也不能证明锚点不沿台阶走、角还在。

改这条检查，不要另开缝份、布纹、刀口或效果图：

1. 先在真实 PSD 上找出原先那串台阶所在的直边，范围是这条直边两端的角点之间，不要再用一个会漏掉邻点的固定小框。整段 bulge 约 4.92 的那 6 个点里，超过 `0.85` 的拱不要收成一条弦。
2. 断言这段直边上的锚点不按大约 `0.49` px 的栅格台阶排列。角点还在。直边手柄仍在锚点上（现有零手柄，不要新增毫米公差，不要写「零偏差」）。
3. 在这张 `2XL.psd` 上另断言一条真实弧线：路径不断开，没有被收成直线，直边也没有被修圆。选不出弧线就停下来写明哪条边没验证，不要用合成椭圆代替。
4. 先让新检查在当前代码上失败，再改拟合。失败原因必须是台阶或弧线，不能靠放宽 `<=3`、放宽 `0.85` 或把旧测试阈值改松来变绿。
5. 保留已经通过的 `test_shallow_parabola_above_straight_gate_keeps_multiple_segments` 和 `test_straight_candidate_rejected_for_escape_is_not_recreated`。

## 禁止

- 不改 `contracts/`、`manifest.yaml`、`docs/01-需求/`。
- 不实现效果图部位裁剪，不调用 SAM、Semantic-SAM、PartGLEE。
- 不抄 `e:\anyu_work\new_pattern-workshop\pattern-workshop` 和 `e:\Nine_Cats\tailoring-clothes-plugin`。
- 不启动长期服务。

## 验证

`.venv\Scripts\python.exe -m unittest tests.test_pattern_notches tests.test_auto_psd`
`.venv\Scripts\python.exe -m unittest tests.test_psd_contour_regression`

回复写明：改了哪个函数、真实 PSD 路径、直边角点之间改前改后的锚点、弧线那条边的改前改后、两条命令的退出码。修不好就写还差什么。不要说方向问题已解决，不要说 F-02 已关闭。

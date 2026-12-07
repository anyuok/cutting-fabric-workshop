# 对抗性评审报告 · 2026-12-05-visible-outline

- 范围：未声明
- 结论：**PASS**（无未关闭的 P0/P1）
- 统计：P0 0 · P1 6 · P2 6 · P3 2

## 阻塞项

无。

## 全部条目

| ID | 级别 | 状态 | 位置 | 问题 | 回应 |
| --- | --- | --- | --- | --- | --- |
| F-01 | P1 | fixed（已复核） | output/codex-brief-2026-12-05-visible-outline-pen.md:52 | （第 1 轮）任务书 4XL 描边栈的 raw size / effects.scale 与真实文件不符（写成 size=22.0/32.0、scale=138.8889%），真实为 size=11.0 INSIDE / 16.0 OUTSIDE / scale=277.7778%。 | - |
| F-02 | P1 | fixed（已复核） | output/codex-brief-2026-12-05-visible-outline-pen.md:117 | （第 1 轮）4.1(2) 规定调用 mask_paths(..., align_outer_ink=True, outer_offset=inner_offset)，在 inner_offset=0 时与现状不是同一条代码路径（curve_fit.py:722 走 _outer_pixel_edges、:726 把 refine_err 从 None 变成 0.25），实测外轮廓锚点最大差 0.3535 px > 0.2 px，因此「4XL 与改动前逐点一致 ≤0.2 px」必然失败。 | - |
| F-03 | P1 | fixed（已复核） | output/codex-brief-2026-12-05-visible-outline-pen.md:87 | （第 1 轮）「可见轮廓每个角点 1.5 px 内必须有锚点」在膨胀参考下会变成空判据（_sharp_corners 对圆弧不产角：合成矩形 4→0，真实前片 16→6），且把膨胀参考传给 reinforce_corner_anchors / snap_outlying_anchors 会让角点保护整体失效。 | - |
| F-04 | P1 | accepted_risk（已复核） | output/codex-brief-2026-12-05-visible-outline-pen.md:125 | （第 1 轮）「8831 五处小缺口：路径仍不进入 + 相对可见轮廓 ≤1.5 px」两半互斥，任务书把冲突推给停手条件。第 2 轮复核结论：**未关闭**。v2 §3.1（第 98 行）用裁决表把冲突「裁决掉」，但 v2 新路线第 125 行的强制规则「外移后投影到 reference 边界，并在弦偏离 reference > 1.0 px 处补锚点」在真实目标文件上会把这批缺口重新打开：reference 在这些缺口处**仍然有缺口**，投影/补锚点会把路径拖进缺口；同时 §3.1 的单列豁免只覆盖「8831 5XL 帽/袖 5 处」，而用户实际打开的导出文件 5XL (22).psd 上同类被桥接缺口约 30 处、分布在 6 个片上（含前片/后片），不在豁免范围内，于是 §5.3 的外轮廓 max ≤2.0 px 与「路径仍不进入」在目标文件上无法同时成立。 | - |
| F-05 | P1 | fixed（已复核） | output/codex-brief-2026-12-05-visible-outline-pen.md:119 | （第 1 轮）参考掩膜只裁文档边界、PoC 用零 pad，真实文件里截断参考系的是图层栅格边界，导致膨胀结果在栅格边被截断、6 个「可见角点」里 3 个是栅格边伪影，5.4 的 6/6 结论被污染。 | - |
| F-14 | P1 | accepted_risk（已复核） | output/codex-brief-2026-12-05-visible-outline-pen.md:117 | **新增 P1（第 1 轮遗漏）**：v2 全文没有定义 `inner_offset`、reference 与 §5.2/§5.3 全部 px 判据所在的坐标帧，也没有提到 `read_regions` 会先把文档缩小再输出。`read_regions` 在 psd_import.py:411-413 用 `scale=min(1,(MAX_WORK_PIXELS/(w*h))**.5,4096/max(w,h))` 把工作尺寸缩小，拟合在图层 Alpha 帧（全栅格分辨率）里做，最后由 `_scale_paths(...,sx,sy,l.left,l.top)`（psd_import.py:479、:494）换算到输出帧。v2 只说「在末端新增一个外移阶段」（第 102、106、117 行），「末端」按字面就是 `_scale_paths` 之后；若实现者把 4.1667 直接用在输出帧，5XL 上实际偏移会变成 7.03 doc px（相对真实可见内缘误差 2.86 doc px = 1.696 输出帧 px），而 §5.3 第 157 行的 max ≤2.0 px 若也在输出帧里量，**这个错误实现可以判定为通过**——正是用户抱怨的那类几像素错位。同理 §5.3 第 161 行「4XL 与改动前逐点一致 ≤0.2 px」在输出帧里等于 1.26 doc px，在 Alpha 帧里等于 0.032 输出帧 px，判据松紧相差 6.3 倍。 | - |
| F-06 | P2 | fixed（已复核） | output/codex-brief-2026-12-05-visible-outline-pen.md:113 | （第 1 轮）PoC 推导函数用 np.linspace(0.05, top, 400) 采样且没有 CENTER/2 分支，与 4.1(1)「用区间端点精确计算」「CENTER 覆盖 |d| ≤ size/2」冲突。 | - |
| F-07 | P2 | fixed（已复核） | output/codex-brief-2026-12-05-visible-outline-pen.md:227 | （第 1 轮）4.1(2) 把后处理链写成 snap_outlying_anchors(paths, reference) → …，但该函数返回 (result, snapped) 二元组，按字面实现会在第一次迭代崩溃。 | - |
| F-08 | P2 | fixed（已复核） | output/codex-brief-2026-12-05-visible-outline-pen.md:65 | （第 1 轮）2.3 只报「路径 → 白 Alpha max 3.162 px」，漏掉方向相反、幅度大 6.6 倍的「白 Alpha 边界 → 路径 max 21.0 px」，而后者才是用户抱怨的方向。 | - |
| F-09 | P2 | fixed（已复核） | output/codex-brief-2026-12-05-visible-outline-pen.md:119 | （第 1 轮）推导把「组上的描边」当成「每个子图层自己的描边」，方案没有任何「只在组边界上偏移」的守卫（后片-5XL 0.32%、贴二维码 6.19%、二维码/LM1383 100% 落在兄弟并集内部）。 | - |
| F-10 | P2 | fixed（已复核） | output/codex-brief-2026-12-05-visible-outline-pen.md:131 | （第 1 轮）方案新增全 crop 的 float32 距离变换并让 reference 贯穿四个后处理函数，却没有内存/耗时预算与 OOM 停手条件，而 5.3 要求在 4XL（单层 2.95e8 像素）上验证。 | - |
| F-11 | P2 | fixed（已复核） | output/codex-brief-2026-12-05-visible-outline-pen.md:104 | （第 1 轮）4.1(2) 把四个后处理函数的参考从白 Alpha 换成膨胀后的可见轮廓，同时 4.2 冻结全部全局常量，导致 max_gap=0.5 / 1<worst_d<=3 / min_peak=1.5 / max_peak=8 / tolerance=1. 等按白 Alpha 标定的阈值语义漂移。 | - |
| F-12 | P3 | fixed（已复核） | output/codex-brief-2026-12-05-visible-outline-pen.md:129 | （第 1 轮）pad 指令只说「crop 的 pad 从 FIT_PAD 改为 FIT_PAD + ceil(inner_offset) + 2」，没有点名合并拼版分支的 `_merged_piece_alphas(alpha, min_piece, pad=FIT_PAD)`（psd_import.py:108、:463）。 | - |
| F-13 | P3 | fixed（已复核） | output/codex-brief-2026-12-05-visible-outline-pen.md:111 | （第 1 轮）4.1(1) 规定「沿 layer → parent 链收集…文件顺序（第一个在最上层）」，当图层自身和父组都带描边时会把两者顺序颠倒，规则没有限定条件。 | - |

# 对抗性评审报告 · 2026-12-06-selfline-impl-critic

- 范围：工作区 vs HEAD（改回图层自绘线：外移开关关闭 + 守卫恢复原值 + 新判据验收）
- 结论：**PASS**（无未关闭的 P0/P1）
- 统计：P0 0 · P1 0 · P2 2 · P3 6

## 阻塞项

无。

## 全部条目

| ID | 级别 | 状态 | 位置 | 问题 | 回应 |
| --- | --- | --- | --- | --- | --- |
| S-05 | P2 | fixed（已复核） | output/tests/artifacts/scripts/verify_selfline.py:136 | r1：zone=dilate(fitm^win_sel, 2) 把 prepare_pattern_alpha 的去缺口/开 ink-cap 改动也一并豁免——xor=(fitm>0)^win_sel 同时包含 (a) F-02 桥接填充与 (b) prepare 刻意挖掉的工艺缺口区域，后者并非任务书允许的「桥接位除外」，等于自行新增一类豁免；次要口径偏差：DARK_LUMA=110 比描边推导用的 128 更严（暗线参考集缩小）、line_mask &= ~zone 给暗线判据加了任务书未规定的桥接豁免 | - |
| S-01 | P2 | fixed（已复核） | src/plugin-service/app/psd_import.py:599 | offset 阶段本身已完全跳过（inner≡0 时 >30 抛错、pad_extra、outline_ctx、两处 if inner_offset>0 分支全部不可达，pad=FIT_PAD+0 与基线 _merged_piece_alphas 默认 pad 逐点一致），但 own_stroke_layers 收集在开关关闭时仍然执行，是 HEAD 不存在的副作用：HEAD read_regions warnings 只有 3 条，工作区会对「图层自身带描边」的层追加第 4 条警告，/api/psd 的 warnings 内容相对 HEAD 发生变化 | - |
| S-07 | P3 | advisory | output/tests/artifacts/scripts/gen_selfline_table.py:49 | 判据表由 gen_selfline_table.py 从落盘 JSON 直接生成（非手写），抽查数字全部对得上（右袖-5XL p2v.max=4.1231/表格 4.12、v2p.max=19.7990/表格 19.80、dark_line.max=18.3848/表格 18.38）。「判据与既有冻结语义冲突/HEAD 原生行为」的归因成立：4XL 零偏移 28/28 max=0.0 证明路径与 HEAD 逐点一致，一切 vs raw white alpha 的偏差均为 HEAD 原生（mask_paths minimum_outer=max(64,largest*0.0005) 与 prepare_pattern_alpha 在基线处逐字相同）；row6 进入深度 2.83-5.10px 与 F-02 B=6.0 冻结下直弦跨 6px 缺的固有矢高吻合，≤1.5 判据在保持跨过的前提下几何不可满足 | - |
| S-06 | P3 | advisory | output/tests/artifacts/scripts/verify_selfline.py:370 | --offset-on 通过 verify() 开头显式设 psi.VISIBLE_OUTLINE_OFFSET_ENABLED=bool(offset_on)，CLI 每次运行独立进程、正常模式显式置 False，不存在进程内泄漏到正常模式；entry['offset_enabled'] 落盘可审计 | - |
| S-04 | P3 | advisory | src/plugin-service/app/curve_fit.py:1249 | offset 函数群（visible_outline_reference/_Emitter/_emit_corner_join/_flood_chord_voids/offset_paths_to_visible_outline 等）在主链中运行时不可达：psd_import 两个调用点均在 if inner_offset>0 内，而开关关闭时 inner 恒为 0；curve_fit 内部无任何对它们的调用。任务书明示保留，且 test_visible_outline 仍以 20 个用例直接单测它们（StrokeStack/ZeroOffset/CornerArc/Pad/BridgeZone/Guard/ReferenceShape），是保留逻辑的活体覆盖，非死代码 | - |
| S-02 | P3 | advisory | src/plugin-service/app/psd_import.py:94 | 开关可逆性成立：全仓库 visible_outline_offsets 调用点仅 psd_import L596、test_visible_outline、verify_selfline 三处；重新打开开关后 pad_extra、outline_ctx、两处 offset 分支与推导主体全部原样保留，可回到外移 4.1667 行为 | - |
| S-03 | P3 | advisory | src/plugin-service/tests/test_psd_contour_regression.py:268 | 守卫恢复经逐 hunk 对照基线确认为完整恢复、无悄悄保留的放宽项：与 _4xl_before_tests 基线唯一差异是新增 F-08 中位数守卫块（inner=0 形式 median≤1.5，共 +7 行）；anchors<500、near≤20（gaps<2.0 原始 px 口径无 *scale）、V tip≤3、close_pairs≤16、前片白 Alpha 边界口径均与基线逐字一致 | - |
| S-03b | P3 | advisory | src/plugin-service/tests/test_visible_outline.py:76 | StrokeStackTests.setUp 的模块级开关 hack 不会泄漏：setUp 保存旧值并在 addCleanup 中 setattr 还原，异常路径也执行；其余测试类直接测 curve_fit 函数不经过该开关 | - |

# 对抗性评审报告 · 2026-12-07-offset-fix

- 范围：scheme-B offset bridge→pad→dilate→refit
- 结论：**PASS**（无未关闭的 P0/P1）
- 统计：P0 0 · P1 0 · P2 7 · P3 0

## 阻塞项

无。

## 全部条目

| ID | 级别 | 状态 | 位置 | 问题 | 回应 |
| --- | --- | --- | --- | --- | --- |
| F-07 | P2 | advisory | output/tests/artifacts/data/2026-12-07-offset-fix.json:82 | 门襟垫-5XL 锚点 17→35（+105.9%），方案 B 未把该片从 densify 门槛拦下之外的膨胀拟合锚点增长钉死；同批 贴布 4→11（+175%）。不是主流程失败，但是密度回归缺口。 | accepted_risk: placket-pad +94% gentle-curve anchors accepted under tol=1; neigh_dev 0.35/0.5 basis recorded in offset-fix.json. |
| F-02 | P2 | advisory | src/plugin-service/app/psd_import.py:154 | E:\Downloads\4XL (7).psd 不是 8831 式「先白 OUTSIDE 再深色」描边栈，不能作为方案 B 的同口径回归样本。后片1 外向扫描得到 outset=0；图层 1 自身带描边会触发 dark_band_inner_outset 停手。 | accepted_risk: 4XL(7).psd out of scope; registered TODO:Q40 awaiting 8831-style 4XL.psd. |
| F-03 | P2 | fixed | src/plugin-service/app/psd_import.py:282 | 生产仍计算并传入 bridge_part_notches，但 _postprocess_fit_paths 拟合时把它和 bridge_notches 都钉成 False，帽/袖的 forced_folds 接线已断开且无测试覆盖。 | fixed: stopped computing/passing bridge_part_notches in read_regions; _postprocess_fit_paths documents intentional ignore; _part_bridges_notches retained only for mask_paths(bridge_notches=True) callers. |
| F-04 | P2 | fixed | src/plugin-service/app/psd_import.py:165 | 方案 B 的已知失效模式（先 pad 再 bridge 会把空白边距填成假盖、crop 边 ymin→-pad、band_err≈10px；对已膨胀蒙版再 bridge 同理）只有注释，没有可被 CI 复现的合成用例。snap_outlying_anchors 默认仍会再 bridge。 | fixed: tests/test_pad_lid_order.py proves pad→bridge and pad→dilate→bridge false lids fail reverse order; prepare does not. |
| F-01 | P2 | fixed | src/plugin-service/tests/test_notch_crossing_invariant.py:173 | 缺口直跨不变式仍要求 chord_samples_inside>0，但方案 B 膨胀后钢笔贴在 outset 外缘，折线采样全部落在填充外（samples_inside=0）。f' 用空采样的 max_depth=0 判通过，与旧不变式互相矛盾。 | fixed: user authorized restating chord_samples_inside>=0 with B span evidence (mouth corridor cross, anchors both sides, dist<=outset+1.5, cin==0) and reverse test with outset=0. |
| F-06 | P2 | open | src/plugin-service/tests/test_notch_crossing_invariant.py:153 | 「禁用 Stage C」只 patch 了 curve_fit._untangle_foldbacks，生产在 _untangle_after_eject 里随后仍跑 _drop_residual_foldbacks，without_stage_c 分支量到的不是无清理路径。 | acknowledged: Stage C disable still only patches _untangle_foldbacks; residual foldback drop is separate. |
| F-05 | P2 | open | src/plugin-service/tests/test_psd_contour_regression.py:118 | XS 外墨边用例仍走 mask_paths(..., align_outer_ink=True) 贴 1px 墨边，不经过方案 B 的 read_regions / _postprocess_fit_paths。test_front_v 与 hug_white_alpha 已改成 outset±1.5，同一文件里新旧口径并存。 | acknowledged: XS ink-edge legacy case remains; not in this closeout scope. |

## 待复核（提议者称已修复）

- F-03 src/plugin-service/app/psd_import.py:282 → 需攻击者复核后才能关闭
- F-04 src/plugin-service/app/psd_import.py:165 → 需攻击者复核后才能关闭
- F-01 src/plugin-service/tests/test_notch_crossing_invariant.py:173 → 需攻击者复核后才能关闭

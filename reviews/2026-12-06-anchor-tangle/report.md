# 对抗性评审报告 · 2026-12-06-anchor-tangle

- 范围：curve_fit.reinforce_corner_anchors 新增 Stage C（折返打结清理）+ 只读验收脚本 + 合成回归测试；判据与硬约束见用户任务书（2026-12-06，U 底左角）
- 结论：**PASS**（无未关闭的 P0/P1）
- 统计：P0 0 · P1 5 · P2 9 · P3 13

## 阻塞项

无。

## 全部条目

| ID | 级别 | 状态 | 位置 | 问题 | 回应 |
| --- | --- | --- | --- | --- | --- |
| A-04 | P1 | fixed（已复核） | output/tests/artifacts/scripts/verify_no_anchor_tangles.py:282 | 验收只做计数与缺口回归，没有度量被改动的 U 底角；LEFT 拐角内切 0.98→1.85px 未被断言 | - |
| A-05 | P1 | fixed（已复核） | output/tests/artifacts/scripts/verify_no_anchor_tangles.py:505 | 4XL 回归门禁只看冻结 before 的片名，缺片静默跳过，且纯计数无法发现整体搬移 | - |
| A-01 | P1 | fixed（已复核） | src/plugin-service/app/curve_fit.py:1026 | 邻域最大值会被无关弦钉住，导致删除守卫在关键场景失效（U 底拐角被切仍放行） | - |
| A-02 | P1 | fixed（已复核） | src/plugin-service/app/curve_fit.py:1038 | 同轮批量删除未按整体几何复核，可能一次提交越界的组合删除 | - |
| A-03 | P1 | fixed（已复核） | src/plugin-service/app/curve_fit.py:896 | _seg_samples 取柄顺序反了（a[2:4]/b[4:6]），带柄邻居处的贝塞尔重建错误 | - |
| A-07 | P2 | fixed（已复核） | output/tests/artifacts/scripts/verify_no_anchor_tangles.py:144 | 缺口内采样按片聚合，一处改善可掩盖另一处恶化 | - |
| A-08 | P2 | fixed（已复核） | output/tests/artifacts/scripts/verify_no_anchor_tangles.py:282 | c1 只断言 LEFT，镜像右角未进入门禁 | - |
| B-02 | P2 | fixed（已复核） | output/tests/artifacts/scripts/verify_no_anchor_tangles.py:505 | 4XL 门禁可被「新增片名不被遍历 / 同名 region 互相覆盖 / 无几何断言」三种方式绕过 | - |
| A-06 | P2 | fixed（已复核） | src/plugin-service/app/curve_fit.py:1202 | Stage C 放在 reinforce 内，无角点的裁片不会做打结清理 | - |
| A-09 | P2 | fixed（已复核） | src/plugin-service/app/curve_fit.py:1003 | 每轮候选 O(n) 次全路径采样，最坏 O(n^3)，无性能证据 | - |
| A-11 | P2 | fixed（已复核） | src/plugin-service/app/curve_fit.py:1012 | 带柄锚点的真实曲线超出弦，角度/距离判据不成立 | - |
| B-01 | P2 | fixed（已复核） | src/plugin-service/app/curve_fit.py:1005 | 无「路径至少保留 3 节点」下限，3 节点薄片可被连续删到 1 节点，导出零面积子路径 | - |
| B-03 | P2 | open（已复核） | src/plugin-service/app/curve_fit.py:1231 | ① `if not corners:` 是死代码（回执「两处早退」说法不成立）；② corner_mask 仍由未过 convexity 的 corners 绘制，缺口嘴部仍可驱动 Stage A/B 插点（未爆隐患） | - |
| A-10 | P2 | fixed（已复核） | src/plugin-service/tests/test_anchor_untangle.py:67 | Stage C 无任何回归测试，删除守卫坏掉不会被发现 | - |
| A-15 | P3 | fixed（已复核） | output/tests/artifacts/scripts/scan_anchor_tangles.py:40 | 官方扫描只扫 paths[0]，多发/孔内打结不可见，与 verify 的「全路径」口径不一致 | - |
| A-17 | P3 | fixed（已复核） | output/tests/artifacts/scripts/verify_no_anchor_tangles.py:359 | c4 的缺口 fill 建在 prepare_pattern_alpha 之后，与生产 reinforce 用 raw alpha 建的 fill 不是同一集合 | - |
| B-06 | P3 | fixed（已复核） | output/tests/artifacts/scripts/verify_no_anchor_tangles.py:130 | c1 的边距用折线采样，与生产守卫的贝塞尔采样不是同一条曲线 | - |
| C-01 | P3 | fixed（已复核） | output/tests/artifacts/scripts/verify_no_anchor_tangles.py:282 | c1 门限与被测值恰为 2.0 且比较发生在 round(·,2) 之后，真实值 2.004 也会 pass；2.0 比 c3 的 1.5 松 | - |
| C-03 | P3 | fixed（已复核） | output/tests/artifacts/scripts/verify_no_anchor_tangles.py:231 | 注释把 6 列标成 (x, out-handle, in-handle)，与 read_piece_paths 实际顺序相反 | - |
| A-12 | P3 | rejected（已复核） | src/plugin-service/app/curve_fit.py:922 | 外围建议改用有符号距离，以便阻止路径外扩 | - |
| A-13 | P3 | fixed（已复核） | src/plugin-service/app/curve_fit.py:922 | docstring 称边界处距离为 0，与 cv2 像素中心距离不符 | - |
| A-14 | P3 | fixed（已复核） | src/plugin-service/app/curve_fit.py:1121 | edge_dist（两张 DT）无条件计算，对不需要 Stage C 的裁片是纯开销 | - |
| A-16 | P3 | fixed（已复核） | src/plugin-service/app/curve_fit.py:930 | 注释写死 9.15px / 3.162px / 4-knots 会腐烂 | - |
| A-18 | P3 | fixed（已复核） | src/plugin-service/app/curve_fit.py:1 | Critic 无执行权，无法独立核验 diff 与哈希 | - |
| B-05 | P3 | fixed（已复核） | src/plugin-service/app/curve_fit.py:909 | 采样按弦长计，带柄邻居的弧长可达 1.5-2 倍，1 样本/px 可能漏掉 1-2px 偏差峰 | - |
| C-02 | P3 | fixed（已复核） | src/plugin-service/app/curve_fit.py:897 | _seg_samples docstring 仍写 ~1px spacing，与实际 1.5 样本/px 不符 | - |
| B-04 | P3 | open（已复核） | src/plugin-service/tests/test_anchor_untangle.py:86 | 新增的弦守卫与批量回退分支无覆盖；用例 2 的 90° 角本来就不在候选中，属恒真断言 | - |

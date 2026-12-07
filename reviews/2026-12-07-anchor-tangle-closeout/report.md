# 对抗性评审报告 · 2026-12-07-anchor-tangle-closeout

- 范围：Q32 Stage A/B 守卫撤回、Stage A0 等价性、B-03/B-04、5XL 缺口回归、4XL 判据 7、Q33 两道最近锚点门槛及四处来源复核、Q37 三分支与同锐角归因复核、28 片原始锐角覆盖
- 结论：**PASS**（无未关闭的 P0/P1）
- 统计：P0 0 · P1 1 · P2 5 · P3 1

## 阻塞项

无。

## 全部条目

| ID | 级别 | 状态 | 位置 | 问题 | 回应 |
| --- | --- | --- | --- | --- | --- |
| C-01 | P1 | fixed（已复核） | reviews/2026-12-07-anchor-tangle-closeout/fourxl-criterion-7.json:541 | Q37 的 4XL 判据 7 已满足。后片1-16 实测 6.0 piece px，由同一实际锐角的两次 Stage A 插点产生，三项复核均通过分支 2。 | 按 Q37 同步改写判据和实现。2.5 piece px 内匹配；超限仅在同一真实锐角的两版入口、实际落点和最终覆盖证据齐备且满足门槛时接受。各片 1.5 doc px 原门禁独立生效。四处位移的分支与 a/b/c 结果见 fourxl-criterion-7.json，几何复核见 fourxl-q37-provenance.json，边界用例见 fourxl-q37-branch-probe.json。 |
| C-02 | P2 | fixed（已复核） | output/tests/artifacts/scripts/verify_closeout_fourxl.py:92 | 审计旧版把 Stage B 直边中继归为角落落锚，可让超出判据 7 的变化误通过。 | - |
| C-04 | P2 | fixed（已复核） | output/tests/artifacts/scripts/verify_closeout_fourxl.py:70 | Q37 同锐角归因曾由等距候选的列表顺序决定，更新后只接受两版可唯一定位的同一锐角。 | - |
| B-03-1 | P2 | fixed（已复核） | src/plugin-service/app/curve_fit.py:1198 | B-03 ① 的重复无角点分支已删除，唯一可达的无角点早退仍运行 Stage C。 | 保留无候选时直达 Stage C 的分支；5XL/4XL 对照的 early_exit 记录合成试件命中该分支。 |
| B-03-2 | P2 | accepted_risk | src/plugin-service/app/curve_fit.py:1233 | Stage A/B 继续使用包含凹角和缺口嘴部的 corner_mask，存在贴近填充区增加锚点的风险，Q32 人工接受该残余风险。 | 按用户书面裁决 Q32 撤回两处 Stage A/B 守卫，保留 Stage A0。代理指标无法区分真实凹角、真实凸尖角和缺口嘴部；两版试跑各自破坏真实行为，第三版未批准。存档量测和新不变式结果见 notch-invariant-summary.json。 |
| C-03 | P2 | open | src/plugin-service/tests/test_notch_crossing_invariant.py:147 | 缺口不变式依赖工作区外的 5XL 源文件和忽略目录的 PSD 存档。在缺夹具的环境，普通 unittest 会跳过整条新增测试并退出 0。 | - |
| B-04 | P3 | fixed（已复核） | src/plugin-service/tests/test_anchor_untangle.py:84 | B-04 的替换弦拒绝和批量回退均有决定性测试。 | 替换 90° 用例，新增弦守卫与批量回退验证；各自在移除对应守卫后 EXIT=1，生产回归正常。详见 mutants.json 和 regression.json。 |

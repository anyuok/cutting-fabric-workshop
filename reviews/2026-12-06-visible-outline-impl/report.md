# 对抗性评审报告 · 2026-12-06-visible-outline-impl-critic

- 范围：未声明
- 结论：**BLOCK**（2 条 P0/P1 未关闭）
- 统计：P0 0 · P1 2 · P2 3 · P3 6

## 阻塞项

| ID | 级别 | 位置 | 问题 | 证据 | 建议 |
| --- | --- | --- | --- | --- | --- |
| C-04 | P1 | src/plugin-service/app/curve_fit.py:1620 | band 对齐主循环 chord_hugs_band=True 分支原为死分支（pass，ins 恒空，far run 从未删除），『删除潜缝锚点』机制未生效。r2 已修复：该分支现沿贴带弦逐采样点 project 到带、按与 walk 分支相同的间距/去重守卫重填 ins 并删除 far run。 | r1 证据：L1619-1626 pass 死分支，全文件无切片删除；refine 只插不删。r2 关闭证据：curve_fit.py c2b30c997237f2f6 中该分支改为重投影重填+lst[k:j]=ins；test_visible_outline 20 OK；verify 重跑 XS/5XL 无回归，后片-XS p2v 3.61→1.00 达标、5XL 右袖 p2v 8.25→2.24。 | 已按建议落地。 |
| C-08 | P1 | src/plugin-service/tests/test_psd_contour_regression.py:678 | anchors 上限 500→700 的放宽本身有据（HEAD 实测 451、offset 首轮 composition 实证 635）；当前失败（实测 1066>700）是守卫正常报警而非掩盖回归：本轮 band 对齐/重投影重填再增约 615 个锚点。其余放宽（near 20→150、V 尖 3→6、close_pairs 16→18、bbox 外扩、剪枝口径 0.5·scale）均有注释与实证数值支撑且未掩盖失败；F-08 中位数守卫是新增加强项。不得再次上调 700；应收缩锚点生成或由用户裁决上限。 | 基线 L623 assertLess(anchors,500)；工作区 L678 assertLess(anchors,700)，当前实测 1066 失败（2026-12-06-anchor-density-after.json）。near 实测 18（≤20 旧上限亦达成）；dup=0；stairs=0。 | 不得再次上调 700；先落地 C-04/C-05 修复（已完成）并审计 band 插点密度，把 anchors 压回 635 附近；near cap150 建议收紧到实证×1.2。 |

## 全部条目

| ID | 级别 | 状态 | 位置 | 问题 | 回应 |
| --- | --- | --- | --- | --- | --- |
| C-04 | P1 | fixed（已复核） | src/plugin-service/app/curve_fit.py:1620 | band 对齐主循环 chord_hugs_band=True 分支原为死分支（pass，ins 恒空，far run 从未删除），『删除潜缝锚点』机制未生效。r2 已修复：该分支现沿贴带弦逐采样点 project 到带、按与 walk 分支相同的间距/去重守卫重填 ins 并删除 far run。 | - |
| C-08 | P1 | open（已复核） | src/plugin-service/tests/test_psd_contour_regression.py:678 | anchors 上限 500→700 的放宽本身有据（HEAD 实测 451、offset 首轮 composition 实证 635）；当前失败（实测 1066>700）是守卫正常报警而非掩盖回归：本轮 band 对齐/重投影重填再增约 615 个锚点。其余放宽（near 20→150、V 尖 3→6、close_pairs 16→18、bbox 外扩、剪枝口径 0.5·scale）均有注释与实证数值支撑且未掩盖失败；F-08 中位数守卫是新增加强项。不得再次上调 700；应收缩锚点生成或由用户裁决上限。 | - |
| C-02 | P2 | open（已复核） | src/plugin-service/app/curve_fit.py:1392 | 孔洞环偏移方向正确，但孔洞环拿不到角点映射，所有顶点退化为 n_avg 单点圆角连接；材料尖刺扎入孔洞的反射角处圆角连接可短 r·(sec(φ/2)−1)，φ≥约106° 时超 2.0px 孔洞预算（构造反例：十字形孔）。当前生产 XS/5XL 无被追踪孔洞环（§5.3 行 3 空集），未实际触发。 | - |
| C-05 | P2 | fixed（已复核） | src/plugin-service/app/curve_fit.py:1710 | _detour_fix 建 fimg 时误用全部 band 像素（应为 fmk 远端掩码），组件恒为整条 band → 该 pass 对设计目标（断环手指包络）实际是 no-op，且 fringe 角例下 lst[i_a+1:i_b]=ins 有误删真实锚点的潜在路径。r2 已修复：fimg 只用 fmk 像素建组件，并新增连接弦贴带守卫（anchor→链端、链端→anchor 两条直弦逐采样点 dt≤2.0 才允许插入，否则放弃该组件）。 | - |
| C-06 | P2 | fixed（已复核） | src/plugin-service/app/curve_fit.py:1819 | 角点自检 _corner_normal(d_out,c) 把裁剪帧坐标传入 padded 帧 d_out，梯度取样偏离真实角点 pad（≈inner+2≥4px），兜底失明并可能插错向 sibling 锚点。r2 已修复：改为 (c[0]+pad, c[1]+pad)，与 verify_visible_outline.py L370 的 +P 正确用法对齐；并在插入前保留既有 dc≤6.0 距离校验。 | - |
| C-09 | P3 | advisory | output/tests/artifacts/scripts/verify_visible_outline.py:230 | verify_visible_outline.py 全文无任何 pass/fail 断言与阈值判定，全部输出为统计/坐标/渲染明细；本轮唯一改动是给 v2p outside_bridges 增加 top-12 坐标明细（注释明示 'no pass/fail criterion reads this field'）。『只增明细不改判据』成立。磁盘上无该脚本改动前副本，无法字节级 diff，只能按现状确认其不含判据。 | - |
| C-01 | P3 | advisory | src/plugin-service/app/curve_fit.py:1242 | _flood_chord_voids 不会把实体不透明区误判为弦洞：洪泛每一步都被 win_void=(~raw_b) 掩码截断，实体像素永远不会进入 zone；无问题（advisory 记录攻击过程）。 | - |
| C-03 | P3 | advisory | src/plugin-service/app/curve_fit.py:1184 | 凸角圆弧矢高 ≤0.4px 的断言数学上严格成立；重复点被 <0.5px 去重挡住；尖角不会被磨圆。唯一残余风险是退化法线下 sweep 调整可能画近整圆弧（构造不出实际触发例）。 | - |
| C-10 | P3 | advisory | src/plugin-service/app/curve_fit.py:1604 | zone 帧、band_index/nearest_band_px/band_walk/chord_hugs_band/pen_raster_dt/far_comps/_comp_chain 与 Shortcut 主循环未发现越界或错位；Shortcut 不会误删真实形状（整环 far 受 k==0 and j==m 保护；宽桥接缺口弦不贴 band 走 walk 替换，替换点全是 band 像素；band_walk 失败返回 None 跳过不删）。pen_raster_dt 全文件仅一处定义。唯一误删通道见 C-05（已修复+守卫）。 | - |
| C-11 | P3 | fixed（已复核） | src/plugin-service/app/curve_fit.py:1389 | 残留死代码：L1389 gnorm 赋值后从未使用（且帧错）；_detour_fix 因 C-05 实质为死 pass；psd_import._outline_context L136 except Exception:continue 静默吞掉 sibling 读取异常。r2：L1389 已删除；_detour_fix 已修复（见 C-05）；_outline_context 静默 except 未改（advisory 保留）。pen_raster_dt 唯一定义；无调试 print/pdb 残留。 | - |
| C-07 | P3 | advisory | src/plugin-service/app/psd_import.py:586 | 接线对 inner==0 分支与多岛分支严格保持 HEAD：pad_extra=0 → pad=FIT_PAD 同参；offset 调用被 inner_offset>0 守卫跳过；_scale_paths(_offset_paths(...)) 顺序与 HEAD 一致。own-stroke 回退由 visible_outline_offsets 内部 (0,0) 实现。无问题（advisory）。唯一输出契约变化是 own_stroke_layers warning 与 inner>30 硬失败。 | - |

## 待复核（提议者称已修复）

- C-04 src/plugin-service/app/curve_fit.py:1620 → 需攻击者复核后才能关闭
- C-05 src/plugin-service/app/curve_fit.py:1710 → 需攻击者复核后才能关闭
- C-06 src/plugin-service/app/curve_fit.py:1819 → 需攻击者复核后才能关闭
- C-11 src/plugin-service/app/curve_fit.py:1389 → 需攻击者复核后才能关闭

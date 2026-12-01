# 对抗性评审报告 · review-blue-anchor-detach-v2-2026-11-30

- 范围：proposal-blue-anchors-v2-2026-11-30.md / proposer-blue-anchors-v2-2026-11-30.json / user-decision-2026-11-30.md；目标改为贴白片边缘
- 结论：**PASS**（无未关闭的 P0/P1）
- 统计：P0 0 · P1 7 · P2 5 · P3 0

## 阻塞项

无。

## 全部条目

| ID | 级别 | 状态 | 位置 | 问题 | 回应 |
| --- | --- | --- | --- | --- | --- |
| F-01 | P1 | accepted_risk | output/proposal-blue-anchors-v2-2026-11-30.md:20 | 以 mask_paths(white,1.)（默认 align_outer_ink=False, outer_offset=0）作为主路径并不能满足方案 §6 自己的贴边门槛；用“中位距 0”掩盖了左袖/后片 p95 与 >3px 点数超标。 | - |
| F-02 | P1 | fixed（已复核） | output/proposal-blue-anchors-v2-2026-11-30.md:106 | 新增的 project_anchors_to_alpha_edge 在改动清单里没有任何调用点；按 §3.1 实施后 read_regions 仍只调用裸 mask_paths，残余离边锚点不会被修复。 | - |
| F-03 | P1 | fixed（已复核） | output/proposal-blue-anchors-v2-2026-11-30.md:68 | §2.2 伪代码按字面不可执行且整结点平移写错：list+int 抛 TypeError，float 坐标索引 DT 抛 IndexError，knot+[shift,shift] 生成 8 元素结点而不是平移 3 组坐标。 | - |
| F-04 | P1 | fixed（已复核） | output/proposal-blue-anchors-v2-2026-11-30.md:88 | 去重只把前一段 leaving 手柄归零，没有把后继锚点的 incoming 手柄归零；删除中间锚点后贝塞尔段鼓出，手柄翻转且超出 max_gap=2 / p95<=2 门槛。 | - |
| F-05 | P1 | fixed（已复核） | output/proposal-blue-anchors-v2-2026-11-30.md:60 | 投影边界 B 由 RETR_CCOMP 绘制，包含内孔壁；窄带中的外轮廓锚点会被投到孔壁，且位移小于 proj_max=15 因而不会被拦截，造成跨边界分量跳线。 | - |
| F-07 | P1 | accepted_risk | output/proposal-blue-anchors-v2-2026-11-30.md:142 | 把旧 stroke-outset F-01/F-02 记为 superseded_by_user_decision 不合规：该 status 不在契约枚举内；用户裁决只改目标，未对这两条 finding 作 accepted_risk 书面签字，不满足 AGENTS.md:32 与 SKILL.md:60 的人工书面确认。 | - |
| F-09 | P1 | fixed（已复核） | src/plugin-service/tests/test_psd_contour_regression.py:220 | 改写方案把 :193-232 的密集钢笔采样 DT 检查换成仅锚点 DT，并删掉 :213-216 的裁剪边界检查；锚点贴边不代表曲线贴边，会造成测试跟着代码改的假通过。 | - |
| F-06 | P2 | accepted_risk | output/proposal-blue-anchors-v2-2026-11-30.md:89 | insert_missing_corners 在 dedupe 之后执行且没有二次间距检查，真角距既有锚点 <2px 时会插入相邻锚点，违反方案 :127 自己的“相邻锚点间距≥2px、无重复 label”断言；同时 _sharp_corners 漏检真角，corner coverage 100% 不可证伪。 | - |
| F-08 | P2 | fixed（已复核） | output/proposal-blue-anchors-v2-2026-11-30.md:140 | 要求 Critic/裁决者“写入新评审 report.md”的裁决注记无法通过门禁流程落地：report.md 是脚本每次运行覆盖的生成物，没有自由文本字段。 | - |
| F-10 | P2 | fixed（已复核） | output/proposal-blue-anchors-v2-2026-11-30.md:128 | 贴布 >=8 锚点的硬门槛与 max_span=80 兜底互相矛盾：无 >80px chord 的简单小图形根本达不到 8；贴布插入 8 点后跨度仍达 362px，max_span=80 名存实亡，对真实简单形状是按数字而非按形态细分。 | - |
| F-11 | P2 | fixed（已复核） | output/proposal-blue-anchors-v2-2026-11-30.md:20 | “锚点暴涨来自 align_outer_ink=True 而非 outer_offset=0”表述过度归因：暴涨只发生在 align_outer_ink=True 且 outer_offset<=0 的组合分支；保留 align_outer_ink=True 但设 11.1111 时锚点数不暴涨，只是全部离白片约 11px。 | - |
| F-12 | P2 | fixed（已复核） | output/proposer-blue-anchors-v2-2026-11-30.json:16 | 验证命令中的门禁调用不可按原样执行：占位 reviews/<新评审>/proposer.json 不存在，且 output/proposer-blue-anchors-v2-2026-11-30.json 是 {proposal,...} 结构，不是门禁要求的 {reviewId,role,identity,findings} 对象。 | - |

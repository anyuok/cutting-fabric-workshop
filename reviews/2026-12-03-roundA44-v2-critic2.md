# Round A 44 follow-up（v2）第二轮 Critic 记录

> 说明：第二轮 Critic 当时是上下文隔离的独立评审，但原始返回内容没有在 `reviews/` 下单独落盘。  
> 这里先补档已可核验的 3 个 P1、当前状态与证据路径。**这不是把第一版或第二版方案标为采纳。**

## P1-1：组合候选可能改变 8010/XS 输出

- 原文要点：组合候选（v2）可能在 8010 / XS 上引入未授权变化；完整触发面审计未完成前不能改码。
- 状态：`closed-by-stop`
- 证据：
  - 8010 变化不是自动越界的授权已写入 `docs/07-计划/插件实现任务板-v0.1.md`（A/B 合并修复授权）。
  - `output/tests/artifacts/data/roundA44-combined-4xl3-audit.json`：4XL (3) 7 个 region 变化；
  - `output/tests/artifacts/data/roundA44-combined-only-audit.json`：全量触发面审计；
  - `output/tests/artifacts/documents/roundA44-followup-proposal-2026-12-03.md` §5：7 处判为误触发；
  - `output/tests/artifacts/documents/roundA44-followup-proposal-2026-12-03.md` §6：下一版仍须全量 5XL/XS/3XL/4XL 审计与导出级验收。
- 说明：v2 候选未进入业务代码，因此该 P1 以「不进入实现」方式关闭；不是证明候选安全。

## P1-2：8010 变化必须逐处解释

- 原文要点：8010 变化不再自动等于越界，但每处变化必须给出前后形状对比、数值与回归说明。
- 状态：`closed-for-v2-prototype`
- 证据：
  - `output/tests/artifacts/data/roundA44-combined-4xl3-audit.json`
  - `output/tests/artifacts/documents/roundA44-followup-proposal-2026-12-03.md` §2.2、§5
- 说明：v2 候选在 4XL (3) 上的 7 处变化已逐处给出节点数、双向最大差和判定；均判为误触发。

## P1-3：完整触发面审计与导出级验收未闭合

- 原文要点：完整审计未落盘，证据不闭环。
- 状态：`open`
- 证据：
  - `output/tests/artifacts/data/roundA44-export-shape-semantics.json`（统一口径 baseline）
  - `output/tests/artifacts/data/roundA44-export-shape-semantics-integrated.json`（集成原型）
  - `output/tests/artifacts/data/roundA44-4xl-roundtrip-corrected.json`（round-trip 修正）
  - `output/tests/artifacts/documents/roundA44-integrated-before-after.md`
  - `output/tests/artifacts/data/roundA44-integrated-full-audit-final.json`
- 说明：已交付一次集成原型，但它未通过 Q20 与全量触发面验收。  
  该 P1 保持 `open`，并作为下一版方案的前置条件写进 `roundA44-followup-proposal-2026-12-03.md` §6。

## 新增 P2（2026-12-03 第三轮 Critic）

1. 导出级审计需加 round-trip 逐点校验。
   - 状态：`closed`
   - 证据：
     - `output/tests/artifacts/scripts/audit_roundA44_export_level.py` 已实现 round-trip；
     - `output/tests/artifacts/data/roundA44-export-level-baseline.json` 的 16/16 行均已带 `roundtrip` 字段；
     - JSON 生成时间：2026-12-03 19:42:31，晚于本轮修正请求，且早于本记录更新时间。
2. 若并行工作流再改 `curve_fit.py` / `psd_import.py`，所有基线必须按新 commit 重测并注明 commit 号。
   - 状态：`recorded`
   - 证据：`roundA44-followup-proposal-2026-12-03.md` §6.8。
3. 下一版候选验收必须包含全量 5XL/XS/3XL/4XL 触发面审计 + 导出级 signed distance。
   - 状态：`recorded`
   - 证据：`roundA44-followup-proposal-2026-12-03.md` §6.9。

## v4 独立 Critic（2026-12-03）

上下文隔离的独立 Critic 已复核 `codex-reply-2026-12-03-roundA44-v4.md`、`roundA44-v4-concrete-plan.md` 与本轮导出级证据。结论：**P1-3 保持 open**。

### 通过项

1. 坐标量纲、6px 等弧长角定义、incoming/outgoing 控制柄定义已修正；
2. 具体实现方案已落到函数、参数、节点操作、回退条件与预计节点变化；
3. Q20 两套基准（像素中心 / 透明侧外缘）均已同时报告；
4. 未发现新增白名单、业务开关、独立分支或调用点特例。

### 仍阻断的 P1

1. **4XL round-trip 测量未闭合**：`218.474406 / 67.77217px` 在循环对齐后不复现，`roundA44-4xl-roundtrip-corrected.json` 显示 7 个 region 的 Hausdorff 均在 `0.000233–0.000259px`。该 P1 由「零误触发不满足」改为「round-trip 测量未闭合」，不再据旧数据判几何回归。  
   **v7 修订**：该 JSON 是 baseline 对象，已被 v7 推翻，不能作为 integrated 验收证据。  
   证据：`output/tests/artifacts/data/roundA44-4xl-roundtrip-corrected.json`。
2. **集成原型未通过形状语义与全量审计**：门襟外/里角差与顶点残差改善、局部控制柄非零；但四目标 `outside_fraction` 未达 `≤0.02`，U 底左右角仍 `15.55° / 41.14°`，全量 XS/4XL 仍有广泛 1px 级变化。  
   证据：`output/tests/artifacts/documents/roundA44-integrated-before-after.md`、`output/tests/artifacts/data/roundA44-integrated-full-audit-final.json`。
2a. **4XL generated/readback 节点数不一致已归因**：导出文件中同一 region 同时存在旧矢量蒙版与本次新增的 `裁片路径` 矢量组，审计脚本按 `layer.name` 取首个命中层，因此读到旧路径。  
   证据：`output/tests/artifacts/data/roundA44-integrated-4xl-node-count-attribution.json`、`output/tests/artifacts/documents/roundA44-integrated-before-after.md` §3.1。
3. **候选 A 不满足形状语义**：原始审计窗口与 baseline 不一致；已用修正窗口重跑并如实披露：门襟外/里 `max_abs=2.236px`、`outside_fraction=0.176/0.152`、节点 `+1`，帽片曾出现 `+7` 节点增长。该候选只作为「单纯放宽阈值无效」的旁证，不进入实现。  
   证据：`output/tests/artifacts/data/roundA44-corner-rescue-export.json`（窗口已修正）。

### P1-3 关闭条件

1. 四个目标在两套 Q20 基准下同时满足 `apex_handle_nonzero:true`、方案自设角差阈值、顶点残差与 `outside_fraction ≤0.02`；
2. 4XL (3) 全部 7 个 region round-trip `max_node_delta_px` 回到 `~1e-4` 量级，且 generated/readback 节点数完全一致；
3. 候选导出与 baseline 使用同窗同点，节点减少/增加均有几何解释；
4. 新候选重跑全量 `5XL / XS / 3XL / 4XL` 触发面审计且无新增回归；
5. Q20 裁决落地后按裁决基准复报面积指标。

P0/P1 关闭前不改业务源码，不提交 git，不标「完成」。

## v6 机制级消融（2026-12-03）

上一轮 `roundA44-4xl-roundtrip-corrected.json` 被认定为 baseline 导出对象，不能作为 integrated 验收证据。本轮已改用 `roundA44-4xl3-export-level-integrated.psd` 与正确新增 `裁片路径` 组重做 round-trip，并交付机制级消融。

### 新证据

1. **v6 round-trip 结论已推翻**：当时的取数对象是 baseline 路径，不是 integrated 候选路径；v7 已用同一份候选路径重测并闭合。  
   证据：`output/tests/artifacts/data/roundA44-v7-roundtrip.json`。
2. **4XL median=0 不能证明修复**：v7 补充 mean_signed、正负占比、分侧 p95 与按弧线段分布后，仍判为当前机制不可修。  
   证据：`output/tests/artifacts/data/roundA44-4xl-bias-distribution.json`。
3. **全局 `_refine_arc_handles` 造成非目标扩散**：仅角点机制在 5XL/4XL 无非目标变化，在 XS 有 `2` 处非目标变化；仅弧线机制分别在 5XL/XS/4XL(2)/4XL(3) 产生 `6/23/15/15` 个非目标变化。  
   证据：`output/tests/artifacts/data/roundA44-ablation-full-audit.json`。
4. **门襟改善来自 corner 机制**：`corner` 变体即达到 `20.245935° / 1.000039px` 与 `0.566283° / 2.235954px`；`arc` 变体几乎无贡献。  
   证据：`output/tests/artifacts/data/roundA44-export-shape-semantics-{baseline,corner,arc,integrated}.json`。

### 当前判定（v6 历史判定，已被 v7 取代）

- 四目标继续标「未通过」；
- 「integrated 4XL round-trip 未闭合」仅作为 v6 历史判定保留；该结论已被 v7 的 7/7 region 闭合结果取代；
- 全局 `_refine_arc_handles` 应从下一版集成中移除；
- P1-3 保持 `open`。

### v6 独立 Critic

上下文隔离的独立 Critic 复核后结论：**P1-3 保持 open**。  
其指出的 P2 已同步修正：

1. XS 上 `corner` 变体确有 `2` 处非目标变化，不得写成“无”；
2. reverse 方向只作方向诊断，不参与 round-trip 闭合判定；
3. `nonzero_handles` 与 `apex_handle_nonzero` 不能混用；关闭条件一律用 `apex_handle_nonzero`。

## v7 修正与 corner-only 集成原型（2026-12-03）

### 证据

1. **round-trip 取数修正**：v7 用同一份候选路径与正确新增 `裁片路径` 组比较，7/7 region 闭合，forward `0.000233–0.000259px`。  
   证据：`output/tests/artifacts/data/roundA44-v7-roundtrip.json`、`output/tests/artifacts/data/roundA44-v7-candidate-paths.json`。
2. **reverse 口径修正**：reverse 只作方向诊断，不参与闭合判定。  
   证据：`output/tests/artifacts/documents/roundA44-integrated-before-after.md` §1。
3. **4XL bias 分布级证据**：已补 mean_signed、正负占比、分侧 p95、按弧线段分布；`outside_fraction` 与 `max_abs_px` 仍不达标。  
   证据：`output/tests/artifacts/data/roundA44-4xl-bias-distribution.json`。
4. **4XL 弧线偏移可修性**：在当前通用几何规则与现有机制下不可修，按停手条件停手；移除全局 arc 只是消除非目标扩散，不构成修复。
5. **corner-only 集成原型已交付**：无全局 arc；模块加载后不暴露 `_refine_arc_handles`；四目标仍未通过；4XL 判据仍不达标；XS 有 `2` 处非目标变化。  
   证据：`output/tests/artifacts/documents/roundA44-integrated-before-after.md`、`output/tests/artifacts/scripts/prototype_roundA44_corner_only.py`。

### 独立 Critic 修正

v7 独立 Critic 指出两个 P2，已同步修正：

1. `prototype_roundA44_corner_only.py` 递归调用已修为委托 `prototype_roundA44_ablation.load_variant("corner")`；
2. 文档 §3.3 已标注取自 `roundA44-v7-roundtrip.json` 的 `mode=corner` 行，并说明 `integrated` 与 `corner` 锚点相同、差异仅在控制柄。

### 当前判定

- P1-3 保持 `open`；
- 四目标继续标「未通过」；
- 4XL 三项判据中 `outside_fraction` 与 `max_abs_px` 未达，`median_signed_px` 不作为修复证据；
- 不再用 5XL 的 `corner` 调参冒充 A/B 合并修复完成。

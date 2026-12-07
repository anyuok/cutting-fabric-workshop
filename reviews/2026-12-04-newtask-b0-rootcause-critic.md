# 上下文隔离 Critic 报告：B0 根因重新验证复核（2026-12-04，两轮）

## 0. 落盘说明（必读）

- **本文件是事后转录落盘，不是 Critic 自行写入的文件。**
  两轮评审均以**上下文隔离的独立 subagent**（`code-explorer`，permission mode=`default`，
  只读，未修改任何文件）执行，评审输出完整保存于会话工具结果中；
  但评审当时**未落盘为 `reviews/` 报告文件**。本文件由主会话在 2026-12-04
  依 Critic 原始输出**逐条转录**而成，未增删结论、未改变分级、未改变判定。
- **转录的边界**：
  - 结论、分级（P0/P1/P2）、编号（P0-1…P0-3、P1-1…P1-9、P2-1…P2-8、NEW-1…NEW-15）
    全部来自 Critic 原文，主会话未改写。
  - 主会话仅补充：评审对象清单、上下文隔离说明、本 §0 落盘说明、
    「主会话处置」列（记录被评审报告是否已据此更正）、以及文末 self_sha256。
  - Critic 原文中的文件行号与数据字段引用按原样保留。
- **本报告的存在不改变评审的独立性**：两轮 Critic 均在独立上下文执行，
  未与主会话共享推理链；但「独立报告文件」这一形式要求在本文件落盘前**确实缺失**，
  用户 2026-12-04 已就此提出纠正，本文件为该纠正的产物。

## 1. 评审对象

| 项 | 内容 |
|---|---|
| 主对象 | `output/tests/artifacts/documents/newtask-b0-rootcause-reverify-2026-12-04.md`（B0 根因重新验证报告） |
| 关联对象 | `output/tests/artifacts/documents/newtask-b1-prereg-verdict-2026-12-04.md`（B1 预注册判定报告，见 `reviews/2026-12-04-newtask-b1-prereg-critic.md`） |
| 数据 | `data/newtask-b0/` 全部 JSON：`rootcause-reverify-8831-5XL.json`、`contour-path-trace-8831-5XL.json`、`u-bottom-bridge-and-span-8831-5XL.json`、`rootcause-confirm-8831.json`、`arc-rootcause-8010-4xl3.json`、`arc-curvature-buckets-8010-4xl3.json`、`operator-impact-surface.json`；第二轮新增 `production-caliber-retest.json` |
| 脚本 | `scripts/diagnose_newtask_b0_rootcause.py`、`_trace.py`、`_ubottom.py`、`_confirm.py`、`_arc.py`、`_impact.py`；第二轮新增 `_production_retest.py` |
| 生产源码 | `src/plugin-service/app/curve_fit.py`（`_smooth_open` L20-33、`_sharp_corners` L173-192、`_collapse_narrow_valley_outline` L307-325、`_polyline_keep` L349-369、`_span_segments` L397-430、`contour_path` L463-529、`mask_paths` L695-739）；`src/plugin-service/app/psd_import.py`（`read_regions` L365-453、`_pull_anchors_to_white_alpha` L134-222、`_prune_redundant_anchors` L225-344） |
| 基线 | Git HEAD=`6cab598`；`curve_fit.py` / `psd_import.py` 零 diff |

## 2. 上下文隔离说明

- 两轮评审各由一个**全新上下文的 subagent** 执行，评审者与提议者（主会话）不共享推理链。
- 评审者被明确要求：**只读**，不得修改任何文件，不得写代码。
- 评审者被要求自行读取全部指定产物并回到数据/源码逐项核对，不接受主会话的结论转述。
- 两轮的关系：第一轮评审首版 B0/B1 报告；第二轮评审**主会话据第一轮意见修订后**的版本，
  并被要求逐条判定第一轮 P0/P1 的关闭情况 + 排查修订引入的新问题。

---

# 第一轮评审（对象：首版 B0 报告 + 首版 B1 报告）

## 3. 第一轮总体判定

- **总体：不批准**（B0 根因报告与 B1 判定报告均存在未关闭的 P0/P1，不得作为下一轮假设的冻结依据）。
- **是否应停止：应停止**——但停止的是「B1 这条候选线（阈值选择 → 实现 → 调参）」，
  **不是**「B0 根因诊断」。B0 必须在只读前提下按生产参数重测后才能结案。
- 判定有效性（针对 B1）：`verdict=HYPOTHESIS_FALSIFIED` **在预注册规则下形式成立**
  （可采纳集确实为空），但**结论标签越界**：按 errata-1 自身对首轮的处理先例，
  本轮应标为「判定有效性存疑 / 需用户裁决」，而不是「假设证伪」。停止动作本身不受影响。

## 4. 第一轮 P0 清单

### P0-1 B0 全部 `_smooth_open(radius=9)` 偏差测量使用 `endpoint_guard=0`，与生产的 `endpoint_guard=5` 不一致；报告引用的 59.15px 与 4.0–4.84px 都不是生产口径数值

**问题**：生产链路固定传 guard=5，而所有 B0 诊断脚本显式传 0。guard 带内的点在生产中根本不被平滑（`out[:guard+1]=points[:guard+1]`）。

**证据**
- 生产链路：`psd_import.py:417` 与 `:437` `mask_paths(crop,1.,bridge_part_notches=...)`（`bridge_notches` 默认 True）→ `curve_fit.py:724` `endpoint_guard=5 if bridge_notches else 0` → `curve_fit.py:499` `guard=endpoint_guard if raw_bulge>2. else 0` → `curve_fit.py:508` `_smooth_open(raw_span,radius=9,endpoint_guard=guard)`；guard 语义见 `curve_fit.py:29-32`。
- 诊断脚本一律 guard=0：`diagnose_newtask_b0_confirm.py:164-165`（门襟）、`:235`（弧线）、`diagnose_newtask_b0_ubottom.py:107-108`、`diagnose_newtask_b0_impact.py:102`。
- U 底直接反证：`u-bottom-bridge-and-span-8831-5XL.json` 中 `smooth_r9_max_dev_px=59.145709` 出现在 `smooth_r9_max_dev_index=1`；该 span `chord_gate.bulge_px=73.398351>2` → 生产 guard=5 生效；`span_points_near_u_bottom` 显示 U 底三点 `(1643,1426)/(1605,1427)/(1567,1426)` 位于 span 索引 1/2/3，`u_bottom_walls` 左右 apex 索引 12804/12806（span 起点 12803）→ **两个 apex 与整段谷底都在 guard 带内，生产中这些点完全不被平滑**。
- 弧线侧：报告 §4.2 表中最大偏差 `4.841283px` 落在「>2000px（近直）」桶，而曲率最大桶 max 仅 `2.933237px` → 离群值与曲率无关，与 span 端点效应一致；而 `diagnose_newtask_b0_arc.py:128-134` 只记录 max/mean，**未记录 max 出现位置**，无法排除端点伪影。
- 反向对照：B1 的 `run_newtask_b1_synthetic_errata1.py:105/138/144` 使用 `endpoint_guard=5`，即 B1 比 B0 更贴近生产。
- 冻结规格被污染：`prereg-spec-v1.json:9` 的假设陈述写「实测生产 span 上 max 4.0–59.1px」——该数值并非生产参数下测得。

**影响**：B0 §3.2「被 `_smooth_open` 放大（59.15px）」、§3.3「再被 `_smooth_open` 放大」、§4.1「max 4.0–4.8413px，A0 量级被低估」三条量化结论均无生产口径支撑；U 底「apex 被平滑弧化」的机制归因至少对 apex 点本身不成立（生产中它们保持 raw）。门襟结论不受影响（apex 在 span 内部：`apex_to_start_px=701.72 / apex_to_end_px=271.53`，见 `contour-path-trace-8831-5XL.json`）。

**建议处置**：只读重测——把 confirm / ubottom / arc / impact 四个脚本的 `endpoint_guard` 改为生产的 5（并保留 0 作对照），重算 max/p95 及 max 出现索引；在此之前 B0 §3.2/§3.3/§4 的量化数字与「A0 量级被低估」的结论一律降级为「待生产口径复测」。不得据此进入新假设。

**主会话处置**：已执行只读重测（`diagnose_newtask_b0_production_retest.py` → `production-caliber-retest.json`）。第二轮 Critic 判定为「部分关闭」——见 §9.1 P0-1 与 §10 NEW-1/NEW-3/NEW-5/NEW-6。

### P0-2 报告 §3.1 用**非生产轮廓**推翻 A0「顶点无简化器表示」，与生产链路矛盾；报告内部亦自相矛盾

**问题**：生产中 `_sharp_corners` 的输入是**塌缩后**轮廓，而 reverify 脚本用的是未 bridge、未 `_expanded_outer_mask`、未塌缩的轮廓。用后者证明「apex 有简化器表示」不能推翻 A0 在生产链路中的说法。

**证据**
- 生产顺序：`curve_fit.py:472` `raw=_collapse_narrow_valley_outline(raw)` → `:479` `sharp=_sharp_corners(raw)`。
- 口径差异：`diagnose_newtask_b0_rootcause.py:224-228`（`binary=crop>127` 直接 `RETR_EXTERNAL`，无 bridge、无 expanded）→ `raw_contour_points=14463`；`diagnose_newtask_b0_trace.py:76-89`（bridged + `_expanded_outer_mask` + collapse）→ `raw_points=14310 / after_collapse=14236`。生产 `mask_paths` 走 `curve_fit.py:707-714`（先 bridge 再 expanded），即 trace 口径才是生产口径。
- 数据直接冲突：同一目标 U 底，`rootcause-reverify-8831-5XL.json` 记 `nearest_sharp_corner_px=0.0`、`apex_covered_by_sharp_corners=true`、`sharp_corner_count=32`；`contour-path-trace-8831-5XL.json` 记 `sharp_corners.nearest_px=2.828427（右）/76.026311（左）`、`count=15`。
- 报告 `newtask-b0-rootcause-reverify-2026-12-04.md:62` 与 `:83` 据前者写「A0 的『hole 无保护 + 无简化器顶点表示』两点均不成立」；但同报告 `:66-73` 又说 collapse 删掉了谷底整段（含两个 apex）。**生产口径下 apex 在塌缩后确实无简化器表示（左 76.03px），A0 该点仍成立，且正是 collapse 的直接后果。**
- 门襟同源问题：§2.1 表中「`_sharp_corners` 最近角点 186.78/187.11px」与 ε 扫描来自 4760 点/13 角点的非生产轮廓；生产口径为 `271.532687 / 272.946881`、9 角点（`contour-path-trace`）。方向不变（apex 未被选中），但数值口径混用。

**影响**：§3.1/§3.3 对 A0 的「推翻」不成立；B0 报告与 A0 结论之间的账目关系被错误记录，会误导下一轮（可能重复投入「角点表示」这条已被误判为已排除的线）。

**建议处置**：改写 §3.1——把「raw alpha 上命中 0.0px」明确标注为**塌缩前、非生产轮廓**的观测，并给出塌缩后生产口径的 2.83/76.03px；A0 的「顶点无简化器表示」应恢复为「在生产链路中成立，且由 collapse 造成」，「hole 数=0」这一点可保留（`hole_contour_count_in_crop=0`，与 A0 的 hole 说法确实冲突）。

**主会话处置**：已按此改写 §3.1 与 §3.3。第二轮 Critic 判定 **P0-2 已关闭**（见 §9.1）。

### P0-3 预注册的 S_VALLEY 家族既不触发被确认的根因算子，也不进入任何 admissibility；「同时消除三类失真」中的 U 底一类在本轮完全未被检验

**问题**：假设声称一个机制同时消除三类失真，但 U 底类的根因（collapse）既无有效合成样本，也无判据。

**证据**
- `prereg-spec-v1.json:40-44` 定义 S_VALLEY；`:59-63` 的 A1/A2/A3 只覆盖 S_EDGE / S_CORNER / S_ARC。`run_newtask_b1_synthetic_errata1.py:287-294` 一致（S_VALLEY 结果被计算但不被任何门使用）。
- 样本几何错误：`run_newtask_b1_synthetic_errata1.py:77-89` `valley_polygon` 构造的是「板 + 向下凸出的窄条（tab）」，窄条两侧长度 `depth=220` < `min_flank=500`（`curve_fit.py:307-322`）→ `_collapse_narrow_valley_outline` 的四项条件不可能同时满足，**合成样本根本不触发生产 U 底根因**。数据佐证：`synthetic-threshold-scan-errata1.json` 全部 S_VALLEY `dev_to_polygon_px=0.0`、`anchor_count=9`（与「未触发塌缩、锚点即解析顶点」一致）。生产 U 底的触发参数是 `short=74.0 ≤100`、`incoming=outgoing=1481.19 ≥500`、`inward_both=true`（`rootcause-confirm-8831.json` pair 13）。
- 指标本身对塌缩失明：`:245` 用「锚点到解析多边形边界的最大距离」。塌缩把谷底换成中点，中点仍在解析边界上 → 距离≈0；被删除的两个谷底角点恰在边界上 → 该指标结构上无法检出「角点被删」。
- B0 自身已确认 U 底根因是 collapse（`newtask-b0…md:81-83`），而 prereg 机制（`:10`）只改 `_smooth_open`——**假设与自家根因结论在冻结前就已不一致**。

**影响**：B1 的「证伪」只覆盖门襟/弧线两类（弧线还只用 S_ARC 代理），对 U 底既不能证实也不能证伪；「三类失真共同根因是平滑算子」这一 framing 未被检验。

**建议处置**：在回到用户裁决的清单中显式加入「U 底一类需单独预注册（触发条件忠实的 S_VALLEY + 能检出角点删除的指标，如角点存在性/顶点拓扑而非边界距离）」；同时在 B1 报告 §六 明确「本轮证伪范围不含 U 底」。

**主会话处置**：已在 B1 §六.2 声明。第二轮 Critic 判定 **P0-3 仍未关闭**，且指出主会话给出的机制解释有误（见 §10 NEW-10）。

## 5. 第一轮 P1 清单

### P1-1 errata-1 的 D2 修正不充分；V1 机制自检缺少「apex 丢失须由算子造成」的量级门 → 与首轮同类缺陷以新形式复发，判定效力存疑

**证据**
- errata 的修复只要求 `apex_in_sharp_corners=false` 且 apex 落在 span 内（`prereg-spec-v1-errata-1.json:26`；实现 `run_newtask_b1_synthetic_errata1.py:289-293`）。
- 但 `mechanism_self_check` 显示 S_CORNER_20/30 的 `smooth_r9_dev_at_apex_px=0.526316 / 0.842105`，**均低于 `_polyline_keep` 的 `max_err=0.85`**（`curve_fit.py:393`），其 baseline 残差 2.000815/1.429697 在钳制前就已存在，且钳制只能减小偏差、无法产生 >max_err 的几何信号。
- 首轮 D2 是「机制未复现（apex 被选为角点）」，本轮是「机制未复现（apex 处算子偏差不足以被简化器看见）」——同类。errata-1 对首轮的处理是判为 **invalid run**（`prereg-spec-v1-errata-1.json:9`「判定无效，不是假设证伪」），本轮却直接给 `verdict=HYPOTHESIS_FALSIFIED`（`synthetic-threshold-scan-errata1.json:1412`）并在报告 `:5`/`:76`/`:116` 顶格陈述。

**影响**：结论强度越界；「有效判定」的自我认定与自家先例不一致。

**建议处置**：把 verdict 改述为「按冻结规则可采纳集为空（形式成立）+ 机制覆盖不足导致判定效力存疑」，与首轮同样处理；把「是否为 V1 增加『apex 处算子偏差 > max_err』量级门」作为**唯一**需用户裁决的判据变更项。

**主会话处置**：已降级 verdict 标签。第二轮 Critic 判定「部分关闭」，并指出「与首轮 D2 同类」的类比不严谨（见 §10 NEW-15）。

### P1-2 报告 §四 对 S_CORNER_30 的陈述与数据不符

**证据**：报告 `:94-95`「S_CORNER_20 与 S_CORNER_30 在全部 B 下都不满足 ≤1.5px」。数据（`synthetic-threshold-scan-errata1.json`）：30° 在 B=0.5/0.625/0.75/1.0/1.25/1.5/2.0 为 `1.209116 / 1.283552 / 0.929677 / 1.429697 / 1.429697 / 1.429697 / 1.429697`，**全部 ≤1.5**；仅 B=0.25（`2.045635`）失败。**全轮 A2 失败完全由 S_CORNER_20 单独决定。**

**影响**：失败构成被夸大；「30° 回到 baseline」掩盖了 30° 在中等 B 优于 baseline 的事实（1.209/1.284/0.930 < 1.430）。

**建议处置**：更正 §四 表述为「唯一在全部 B 失败的是 S_CORNER_20；S_CORNER_30 仅在 B=0.25 失败」。

**主会话处置**：已更正。第二轮 Critic 判定 **P1-2 已关闭**（见 §9.1）。

### P1-3 「钳制无效属预期」的论证只对 B≥0.625 成立，对 B≤0.5 方向相反；且真正的机制结论被误归因

**证据**
- 20°：B=0.25 → `3.007998`（**劣于** baseline 2.000815）、B=0.5 → `2.000237`；30°：B=0.25 → `2.045635`（劣于 baseline 1.429697）。即钳制在这些 B 上**生效且使结果变差**，与「钳制无效」相反。
- 结构性冲突（报告未给出）：A2 与钳制机制互斥——B ≤ `max_err=0.85` 时 apex 处几何信号必然低于简化器门限，apex 必被忽略；B > 0.85 时锚点虽产生但偏差 ≥ B。数据印证：S_CORNER_90 的 `corner_apex_anchor_px` 在 B=0.25…2.0 上**精确等于** 0.25/0.5/0.625/0.75/1.0/1.25/1.5/2.0（锚点就是被钳制的 apex 点本身），S_CORNER_75 为 B−0.0692。
- 报告 `:111-112` 把 20°/30° 残差归为「`_polyline_keep` 贪心步进粒度，非平滑算子，不在本轮假设范围」。

**影响**：归因不准确，会把下一轮引向「调 `_polyline_keep` 步进」这种局部调参，而真正的结论是「平滑上界这条路在结构上无法满足 A2，必须改角点保留/简化器语义」。

**建议处置**：§四/§五 补入上述结构性冲突的机械论证（用 90°/75° 的 anchor==B 事实作为证据），并把「机制与 A2 互斥」列为回到用户裁决的核心理由。

**主会话处置**：已补入 B1 §4.1。第二轮 Critic 判定「部分关闭」，并指出**该结构性互斥论证被其自身引用的数据否证**（见 §10 NEW-7、NEW-8）。

### P1-4 预注册指标在「有效运行」中被改动或缺失，且改动方向偏向「通过」

**证据**
- 口径改动：spec `:50` 定义 `edge_stair_removal_px` = 「最终路径…**采样点**到理想直线的最大距离」；errata-1 `:18` 与脚本 `:245` 改为「最终**锚点**到解析多边形边界的最大距离」。锚点口径系统性低估（锚点间弦的中段偏差不被计）。errata `:30-37` 声称「admissibility_thresholds 不变 / 只改真值」，与实际的口径变更不符。
- 指标缺失：spec `:49` `operator_deviation_px`（机制自身的量）在 errata1 运行中**完全未落盘**（脚本 `:240-253` 无此指标）。
- 监控项缺失：spec `:53` `anchor_count`（监控节点膨胀）已落盘但报告全文未提。数据显示 B 显著改变节点数：S_CORNER_90 `9 → 5(B=0.25) → 11(B=2.0)`；S_ARC_600 `36 → 46(B=0.25) → 36`。节点膨胀在 `output/codex-reply-2026-12-03-roundA44-v2.md:82` 曾是硬否决理由（39→80 判违规）。
- V3 门未被执行：errata `:42` 规定「取值完全相同则不得作为 admissibility 依据」；`discriminative_check` 中 S_EDGE 5 个样本有 4 个 `distinct_values=1`（`:1184-1257`），按 V3 字面 A1 应失去依据，但脚本 `:287` 仍用全部 5 个样本判 `A1=true`。报告仅在 §五.2 记为「偏弱」。

**影响**：A1「全 true」不可信（虽不影响本轮结论）；若未来 A2 被修复，A1 会成为无判别力的假通过门。

**建议处置**：报告补齐 `operator_deviation_px` 与 `anchor_count` 结论；显式记录「V3 未执行、A1 按 V3 应视为无判别力」；把「锚点 vs 采样点」口径差异做一次敏感性对照（只读，不改判据）。

**主会话处置**：已补入 B1 §五.2/§五.3/§五.4。第二轮 Critic 判定 **P1-4 已关闭**（见 §9.1）。

### P1-5 B0 §2.3「修复点不是提高角点识别能力，而是给平滑算子加偏差上界」越界，且已被 B1 自身证伪

**证据**：未做「apex 若被 `_sharp_corners` 选中，生产管线是否保留该锚点」的对照实验；B1 的 S_CORNER 全部为 apex 未被选中（`mechanism_self_check` 7/7 `apex_in_sharp_corners=false`），**无「被选中」对照组**。B1 恰好检验了「给平滑算子加偏差上界」并得到 `admissible_bounds=[]`。

**影响**：B0 的处方式结论既无证据支撑，又与本轮实验结果冲突。

**建议处置**：§2.3 降级为「待验证假设」，并明确「角点识别能力未被排除，只是本轮未检验」。

**主会话处置**：已降级。第二轮 Critic 判定 **P1-5 已关闭（措辞层面）**，残留：其量化证据（5.591/4.436px）出自 guard=0 口径，生产口径未重测（见 §10 NEW-4）。

### P1-6 B0 §3.2 把 U 底失真定性为「弧化」，与数据方向相反

**证据**（`rootcause-reverify-8831-5XL.json`）：u_bottom_right 源角 `46.7644°` → 路径角 `72.9713°/72.9374°`（**变大**）；u_bottom_left 源角 `61.4847°` → `139.5533°/169.4961°/163.5166°`（接近折返）。路径转角变大 = 更尖/折返，而非被抹平。对照门襟才是被压小（`48.4683° → 7.9834°`）。报告 `:77` 称「因此被『弧化』」。

**影响**：对 U 底失效形态的定性错误，可能导致下一轮选错修复目标（应先处理 collapse 造成的角点表示丢失与折返/尖刺，而非平滑收缩）。

**建议处置**：改述为「U 底在 collapse 后失去角点表示，路径在 apex 处出现折返/尖刺（转角由 46.8°/61.5° 升至 72.9°/163.5°）」。

**主会话处置**：已改述为 §3.3。第二轮 Critic 判定 **P1-6 已关闭**（见 §9.1）。

### P1-7 停止依据引用了仓库中不存在的规则来源

**证据**：`newtask-b1-prereg-verdict-2026-12-04.md:118-123` 引用「任务书第八节 3 / 第八节 2」。全仓库检索「第八节」「不得自动进入下一轮调参」**均 0 命中**。可核验的授权文本只有 `docs/07-计划/插件实现任务板-v0.1.md:109`（一次授权覆盖「诊断+方案+实现+真实导出级验收」全链，仅在未关闭 P0/P1 或需改变已冻结判据时回到用户裁决）与 `prereg-spec-v1.json:85-93` 的 stop_conditions。

**影响**：停止结论本身仍成立（空集是预注册 stop_condition，且本复核发现未关闭 P0/P1），但引用不可核验。

**建议处置**：把引用改为 `prereg-spec-v1.json:85-93` + 任务板 `:109`。

**主会话处置**：已改为可核验来源。第二轮 Critic 判定 **P1-7 已关闭**（见 §9.1）。

### P1-8 B0 §4.2 的分桶汇总表无对应脚本/数据产物，且「单调上升」不成立

**证据**：`arc-curvature-buckets-8010-4xl3.json` 只有 28 个 region 的 per-region 分桶（`:8-58`）与 `overall_*`（`:60-61`），**无跨 region 汇总**；`scripts/` 下无聚合脚本。报告 `:96-100` 的 `194505/141871/4716/740/1678` 与加权均值无法复核。单调性：`0.101504 → 0.247506 → 0.277398 → 0.271982 → 0.340666`，第三→第四桶**下降**，与 `:102`「单调上升」不符；且最大偏差落在「近直」桶（`4.841283`），与「曲率收缩」机制不符（见 P0-1）。

**建议处置**：补一个只读聚合脚本落盘汇总表，或删除该表；把「单调」改为「总体上升但非单调，且离群值集中在近直桶，来源待定」。

**主会话处置**：重测脚本已补跨 region 聚合与 `max_dev_at` / `region_of_max`。第二轮 Critic 判定「部分关闭」（见 §10 NEW-5、NEW-6）。

### P1-9 同一目标在 B0 内部存在三种轮廓/crop 口径，报告未标注来源

**证据**：前片-5XL：`14463`（reverify，未 bridge/未 expanded）、`14313`（impact，`_merged_piece_alphas` pieces 口径）、`14310`（trace/confirm/ubottom，boundingRect+FIT_PAD）；门襟外：`4760 / 4725 / 4723`。生产单片图层走 boundingRect+FIT_PAD（`psd_import.py:432-437`），故 impact 的 pieces 口径对单片图层非生产口径；reverify 的未 bridge 口径亦非生产口径。

**影响**：§2.1/§3.1 的数值混用两套口径且未注明，外部无法复核。

**建议处置**：报告每张表标注「口径=生产/非生产 + 脚本行号」。

**主会话处置**：已建 §2.4 口径表。第二轮 Critic 判定「部分关闭」，并指出**口径表本身标错**（见 §10 NEW-4）。

## 6. 第一轮 P2 清单

| 编号 | 问题 | 证据 |
|---|---|---|
| P2-1 | confirm 脚本 raw 行的「apex 处偏差 0.0px」是恒等式（raw vs raw），报告 `:41` 将其列为证据列 | `diagnose_newtask_b0_confirm.py:163-166` |
| P2-2 | 字段名 `passes_turn_gate_0p5` 与实现相反（`bool(turn<.5)`；生产 `curve_fit.py:182` `if turn>=.5: continue`，turn 为 cos，即转角>60° 才入选），报告未澄清门方向 | `diagnose_newtask_b0_rootcause.py:146` |
| P2-3 | `operator-impact-surface.json` 与 `diagnose_newtask_b0_impact.py` 未列入报告的脚本/数据表（`:13-19`），其中含关键信息：collapse 的**边界形状**偏差很小（前片-5XL-1 `collapse_max_dev_px=0.973347`、`collapse_points_dev_gt_1px=0`），说明塌缩的损害是「角点表示丢失 + 采样密度突变」而非形状偏移；另 前片-XS-1 亦触发（`removed=75`、`max_dev=1.958434`、`gt_1px=24`），触发面跨尺码 | `operator-impact-surface.json:154-175`、`:211-231` |
| P2-4 | A2 阈值 1.5px 与已冻结的 A0/A1 命中容差 1.5px 同值，与 spec `:5`「阈值只能由合成样本确定」存在张力，需说明来源 | `prereg-spec-v1.json:5,61`；任务板/plan v3.1「A1 命中容差 1.5px」 |
| P2-5 | errata-1 的 V1 门是单向的（只能剔除样本、不会增加），本轮 7/7 通过故无实际放宽，但方向性应声明 | `prereg-spec-v1-errata-1.json:40`；脚本 `:289-293` |
| P2-6 | 合成角点样本未标定到目标量级：真实门襟 38.43°/48.47° 的 apex 锚点残差 `4.436/5.591px`、apex 处算子偏差 `2.085/2.190px`；合成 40°/50° baseline 仅 `2.117/3.215px`、apex 偏差 `1.053/1.474px`。报告 `:53`「baseline 复现了门襟失效」偏乐观（方向复现、量级未复现）。此点对结论方向**有利**（更易的样本仍失败），但报告未指出 | `rootcause-confirm-8831.json` vs `synthetic-threshold-scan-errata1.json:102-113` |
| P2-7 | B1 用未 bridge 的 contour 作 `contour_path` 输入，与生产 `mask_paths`（bridge + expanded）不完全一致，与 `:106-107`「忠实复刻」的声明有出入（本轮样本为简单凸形状，影响小） | `run_newtask_b1_synthetic_errata1.py:232-236` vs `curve_fit.py:707-714` |
| P2-8 | §4.1「弦门 15/120」经复核**正确**（28 region `span_count` 合计 120、`chord_gate_hits` 合计 15），但 15 个命中 span 是「直边弦塌缩」，与弧线失真无因果关系，报告未说明，易被误读为弧线塌弦证据 | `arc-rootcause-8010-4xl3.json`（28 组 `span_count`/`chord_gate_hits`） |

**主会话处置**：P2-3 与 P2-8 已纳入 B0 §3.2 / §4.1；P2-1/2/4/5/6/7 未单独落文。

## 7. 第一轮逐问裁决

**A. 根因结论是否成立**
- **门襟：成立（本次复核中唯一稳健的结论）。** 脚本确实做了 raw / r2 / r9 三输入对照（`diagnose_newtask_b0_confirm.py:163-169`），`_polyline_keep(max_err=.85, max_turn=-1.)` 与生产 `_simplify`（`curve_fit.py:393`）一致；apex 在 span 内部（`apex_dist_in_span_px=0.0`，`apex_to_start/end=701.72/271.53`）故 guard=5 不影响；raw→0.0/1.414px、r2→1.342/0.447px、r9→5.591/4.436px，且与最终生产输出 `apex_to_nearest_node_px=5.591096/4.436344` 一致。逻辑成立，未发现更简单替代解释。**但**「修复点不是提高角点识别能力」越界（P1-5），且 §2.1 的 ε 扫描数值来自非生产轮廓（P0-2）。
- **U 底：机制方向成立（collapse 删 74 点、替换为中点、制造两处 38.013px 跳变，触发条件四项复算无误），但两处关键表述不成立**：①「推翻 A0 顶点无简化器表示」不成立（P0-2）；②「被 `_smooth_open` 放大到 59.15px / apex 被弧化」在生产参数下不成立或方向相反（P0-1、P1-6）。
- **弧线：结论不成立。** max 4.0–4.8413px 系 guard=0 口径、且最大离群值落在近直桶、出现位置未记录（P0-1、P1-8）；「A0 量级被低估」目前无生产口径支撑。

**B. 预注册判定是否有效**
- errata-1 记录的 D1/D2 **缺陷真实**（首轮 `edge_stair_removal_px` 恒 119.85–120.21、`corner_apex_anchor_px` 恒 0.0 与 `synthetic-threshold-scan.json` 的构造一致）；D1 修正充分，**D2 修正不充分**（P1-1）。此外还引入了未声明的口径变更与指标缺失（P1-4）。
- 「S_CORNER_20/30 的 apex 偏差低于 max_err=0.85，钳制无效属预期」**部分成立、部分错误**：对 B≥0.625 成立，对 B≤0.5 不成立且结果更差（P1-3）；更关键的是它掩盖了「钳制机制与 A2 结构互斥」这一真正的证伪理由。
- §五 post-hoc 子集观察的数字经复核**准确**（B=0.25/0.5/0.625 在 40–90° 子集上 max 分别 1.025/1.093/1.011px），**拒绝采纳的处理正确，不构成规避**：符合 `prereg-spec-v1.json:66-70` 的禁止条款与 A1-v2 用户裁决先例（任务板 `:17` 明确拒绝 post-hoc 失败规避）。**但**应同时说明：V1 门本身也是单向剔除规则（P2-5），本轮恰好惰性。

**C. 未关闭的 P0/P1**：P0×3、P1×9（见上）。核心是：测量口径错误（P0-1/P0-2/P1-9）、机制自检不足（P1-1）、判别力不足（P1-4 的 V3 未执行 + P0-3 的 U 底无覆盖）、结论越界（P1-5/P1-6 与 verdict 标签）、证据与结论不匹配（P0-2/P1-2/P1-8）、遗漏更简单根因的检验（P1-5 缺「apex 被选中」对照；P2-3 提示塌缩损害不是形状偏移）。

**D. 是否应停止**
- **应停止**。依据可核验来源：`prereg-spec-v1.json:85-93` 的 stop_conditions 同时命中「可采纳集合为空」「出现未关闭 P0/P1」「需要改变已冻结判据」；任务板 `:109` 亦要求此时回到用户裁决。报告 §六.3 列出的三项待裁决事项方向正确（应补入 P0-3 的 U 底单独预注册、P1-3 的机制-A2 互斥）。
- **存在不违反规则的继续路径，但仅限只读诊断**：①按生产参数（`endpoint_guard=5`、生产轮廓口径）重测 B0 的全部 `_smooth_open` 偏差与 max 位置；②补齐 §4.2 汇总的聚合脚本；③在合成侧补「apex 被 `_sharp_corners` 选中」的对照样本与「触发条件忠实的 S_VALLEY」样本（仅作机制自检与覆盖度证明，**不得用于选 B、不得用于重判 H-bounded-operator**）。这些均属「诊断」授权范围、不改业务源码、不改冻结判据。
- **禁止的路径**：不得以 P1-3 的结构性冲突或 P1-1 的量级门为由，在本轮直接收窄 A2 计入范围或重跑选 B（属 post-hoc 失败规避）。

---

# 第二轮评审（对象：主会话据第一轮意见修订后的 B0/B1 报告 + 新增重测产物）

## 8. 第二轮核对基线

- `curve_fit.py` / `psd_import.py` 未被本轮读取以外的任何操作触碰；报告与脚本均声明 `git status --porcelain` 为空。
- 本轮所有数字均回到 `production-caliber-retest.json`、`contour-path-trace-8831-5XL.json`、`rootcause-confirm-8831.json`、`rootcause-reverify-8831-5XL.json`、`u-bottom-bridge-and-span-8831-5XL.json`、`synthetic-threshold-scan-errata1.json`、`prereg-spec-v1*.json` 与生产源码逐项复核。

## 9. 第二轮对第一轮 P0/P1 的关闭判定

### 9.1 关闭判定表

| 编号 | 判定 | 依据 |
|---|---|---|
| P0-1 | **部分关闭** | guard 复刻忠实（`diagnose_newtask_b0_production_retest.py:80-90` 与 `curve_fit.py:497-505` 逐项一致）；§4.1 聚合表与 `production-caliber-retest.json:10373-10517` 逐项一致。但 §3.4 的 apex 归因错误（NEW-1）、§2.3b 的 span-max 当 apex（NEW-3）、region 级结论无产物（NEW-5）、分桶污染（NEW-6） |
| P0-2 | **已关闭** | §3.1 已恢复生产口径结论：U底右 **2.828427px**、U底左 **76.026311px**、15 角点 —— 与 `contour-path-trace-8831-5XL.json:161-168 / 234-241` 一致；`production-caliber-retest.json:3670-3671` 独立佐证 `sharp_corners_on_production_raw=15` vs `pre_collapse_NONPRODUCTION=16`、`collapse_triggered=true`、`14310 → 14236`。「hole 数=0」保留且正确（`rootcause-reverify-8831-5XL.json:330-331`）。§3.1 正确指出生产链路顺序为 `curve_fit.py:472 collapse` → `:479 _sharp_corners` |
| P0-3 | **仍未关闭** | B1 §六.2 已声明「本轮证伪范围不含 U 底」，方向正确；数据佐证成立（全部 `S_VALLEY_*` 的 `dev_to_polygon_px=0.0`、`anchor_count=9`，见 errata1 json:1142-1166）。但该声明给出的**机制解释是错的**（NEW-10），且 B0 §3.4 的 apex 归因错误使 U 底根因链在生产口径下仍不完整（NEW-1/2）。本轮修订未使其接近关闭 |
| P1-1 | **部分关闭** | 标签已降级为「按冻结规则可采纳集为空 + 判定效力存疑」，方向正确且更保守；§五.2/§五.3/§五.4 三项均与数据一致（V3 未执行：`discriminative_check` 中 `S_EDGE_0/26.5651/45/90` 的 `distinct_values=1`（4/5），而 `A1_edge_stair_removal` 仍为 `true`（json:1168）；口径改动：spec:50 vs errata-1:18；指标缺失：`operator_deviation_px` 在 errata1 运行产物中 0 次出现；`anchor_count` 未分析：S_CORNER_90 9→5(B=0.25)→11(B=2.0)、S_ARC_600 36→46(B=0.25)→36(B=2.0)）。**但** §4.1 新增的「机制与 A2 结构互斥」论证被其自身引用的数据否证（NEW-7）；「与首轮 D2 同类」也不严谨（NEW-15） |
| P1-2 | **已关闭** | §四 8×7 表与 `synthetic-threshold-scan-errata1.json` 逐值一致（baseline 2.000815/1.429697/2.116774/3.214534/3.572677/5.933069/5.473941；B=0.25 3.007998/2.045635/1.013022/1.025427/1.01791/0.180795/0.25；B=2.0 2.000815/1.429697/2.116774/3.214534/3.572677/2.750605/2.0）。「唯一在全部 B 下都失败的是 S_CORNER_20」成立；「S_CORNER_30 仅 B=0.25 失败」成立。残留措辞越界见 NEW-9 |
| P1-3 | **部分关闭** | §4.1 已补入「机制与 A2 结构互斥」并纠正「钳制无效属预期」的范围，方向正确。但两处均含事实错误：互斥论证被自身数据否证（NEW-7）；「B≤0.5 方向相反」应为「仅 B=0.25」（NEW-8） |
| P1-4 | **已关闭** | §五.2/§五.3/§五.4 三条均已写入且与数据一致。§五.1 的 post-hoc 子集数字（1.025/1.093/1.011）经复核准确，拒绝采纳的处理正确，不构成规避 |
| P1-5 | **已关闭（措辞层面）** | §2.3 已改为「待验证假设……本轮未被证实……角点识别能力未被排除，只是本轮未检验」，并列出缺失的对照实验。残留：§2.3 仍以断言形式保留「致命环节是 `_smooth_open(radius=9)`」，其量化证据（`_polyline_keep` 后 apex 锚点 5.591/4.436px）出自 **guard=0** 口径，生产口径未重测（NEW-4） |
| P1-6 | **已关闭** | §3.3 改述为「折返/尖刺」，与数据方向一致：U底右 源角 46.7644°（`rootcause-reverify:281`）→ 路径角 72.9713°（:343/:349）；U底左 源角 61.4847°（:404）→ 139.5533°/169.4961°/163.5166°（:466/:472/:490）；对照门襟被压小 48.4683°→7.9834°（:35/:121） |
| P1-7 | **已关闭** | §六.3 改引 `prereg-spec-v1.json:85-91` 的 `stop_conditions`，其中确实同时包含「selection_rule 的可采纳集合为空」「出现未关闭 P0/P1」「需要改变已冻结判据（a0-threshold-freeze.json）」，可核验 |
| P1-8 | **部分关闭** | 已补：跨 region 聚合 + `max_dev_at` + `region_of_max`，全部落盘于 `production-caliber-retest.json:10373-10517`，与报告表逐项一致；「单调上升不成立」已改述为「总体上升但非单调」。**未关闭**：§4.1 关键更正第 1 条引用的「28 region 各 region 最大偏差最小值从 4.000000px 降到 1.532206px」**无对应产物**（NEW-5）；且分桶口径本身有污染（NEW-6）。这是 P1-8 同类缺陷在小尺度复发 |
| P1-9 | **部分关闭** | §2.4 已建口径表并标注「非生产 / 生产」来源。**但标注本身有错**：§2.4 把「§2.2 三输入对照」标为**生产**口径，而 §2.2 的 `smooth_r9` 最大偏差 4.001033 与重测的 **guard=0** 值完全相同（retest:721、:995），生产 guard=5 为 2.190384（retest:707、:981）。即 §2.2/§2.3 全部数值仍是 guard=0 口径（NEW-4）。§2.3b / §3.4 又新增了「span 最大偏差 vs apex 处偏差」这一未标注的口径混用（NEW-3） |

### 9.2 guard 复刻忠实性核对（第一轮 P0-1 的已成立部分）

`diagnose_newtask_b0_production_retest.py:80-90` 与 `curve_fit.py:497-505` 逐项比对：

| 生产（curve_fit.py） | 重测脚本 | 判定 |
|---|---|---|
| `_,raw_bulge=_sideways(raw_span,raw_span[0],raw_span[-1])`（L498） | `cf._sideways(raw_span, raw_span[0], raw_span[-1])`（L82） | 一致 |
| `guard=endpoint_guard if raw_bulge>2. else 0`（L499） | `guard = endpoint_guard if raw_bulge > 2. else 0`（L83） | 一致 |
| `wide_side_corners=max_x-min_x>=6000.`（L485） | `max_x - min_x >= 6000.`（L84） | 一致 |
| `min(abs(start_xy[0]-min_x),abs(start_xy[0]-max_x),abs(end_xy[0]-min_x),abs(end_xy[0]-max_x))<=1.`（L501-502） | 同式（L86-87） | 一致 |
| `if force_guard_support: guard=9`（L504-505） | 同（L88-89） | 一致 |
| `endpoint_guard=5 if bridge_notches else 0`（curve_fit.py:724），`refine_err=None` → `radius=9`（L508, 726） | `ENDPOINT_GUARD_PROD=5`、`radius=9`（L35, 131） | 一致 |

轮廓口径 `bridge → _expanded_outer_mask(0) → RETR_EXTERNAL → _collapse_narrow_valley_outline → _sharp_corners`（脚本 L52-58, 97-100）与 `mask_paths` L702-728 / `contour_path` L472-483 顺序一致。

## 10. 第二轮新发现问题

### NEW-1（P0）§3.4 的核心更正建立在 U 底左 apex 索引误判上；首轮 P0-1 的原判断实际正确

报告 §3.4 称「U 底左 apex 位于 span 索引 6（超出 guard 带），生产中仍被平滑，偏差 12.392664px」，并据此把首轮 P0-1 的判断判为「部分成立但不完整」。数据不支持：

- `u-bottom-bridge-and-span-8831-5XL.json:62-90` 给出 span 13 的前若干点：索引 0=[1644,1425]、1=[1643,1426]、2=[1605,1427]、**3=[1567,1426]**、4=[1567,1425]、5=[1567,1424]、**6=[1566,1423]**。
- `contour-path-trace-8831-5XL.json:225-232`：U底左 `apex_crop_local=[1568,1427]`，`apex_dist_in_span_px=1.414214` → apex 最近 span 点即索引 3 的 [1567,1426]（距离 √2=1.414 ✓）。
- `u-bottom-bridge-and-span-8831-5XL.json:196-201`：`left_apex_index=12806`、`right_apex_index=12804`，span 起点 `start_index=12803` → 索引 3 / 索引 1。
- `curve_fit.py:29-32`：`out[:guard+1]=points[:guard+1]`、`out[-guard-1:]=points[-guard-1:]`，guard=5 → **保护索引 0..5**。

结论：**两个 apex 均在 guard 带内，生产中完全不被平滑**。重测的 12.392664px 位于索引 6 = [1566,1423]（`production-caliber-retest.json:4248-4252`），是侧壁点，其成因是 collapse 造成的两处 38.013px 序列跳变（`rootcause-confirm-8831.json:6-31`）被 radius-9 移动平均放大。首轮 P0-1 的原判断正确，本轮修订反而引入错误。

**主会话处置**：已撤回并重写 B0 §3.4（两 apex 在 span 13 的 idx 1/3、均在 guard 带内；12.392664px 是 idx 6 侧壁点；根因链改为 collapse → 38px 跳变 → 侧壁平滑放大）。

### NEW-2（P1）§3.4 对 U 底右 apex 的 span 归属与 guard 带判定均错

- 报告称「U 底右 apex 位于 span 12」；`contour-path-trace-8831-5XL.json:191-206` 明确把 `u_bottom_right` 归入 **span 13**（`apex_to_start_px=2.828427`）。
- 报告称 span 12 的生产偏差 1.581139px「出现在索引 1419 即 [1644,1419]，**位于 guard 带内**」；span 12 共 1426 点（retest:4191），guard=5 保护末 6 点即索引 **1420..1425**，索引 1419 **不在** guard 带内（retest:4205-4210）。
- 同一数值 1.581139 亦出现在 span 11（索引 6）与 span 14（索引 1165），是 guard=5 span 的常见侧壁值，非 apex 值。

**主会话处置**：已在 B0 §3.4 更正（U底右在 span 13；span 12 的 idx 1419 不在 guard 带）。

### NEW-3（P1）§2.3b 把「span 最大偏差」当作「apex 处偏差」，且报告内部自相矛盾

- 门襟外：报告 §2.3b 表自列 apex=(251,191)、`2.190384px @[252,192]`（retest:707-712）——二者相差 1.414px，**max 并不在 apex 上**；`contour-path-trace:67` 的 `dev_at_apex_px=2.085433` 才是 apex 值。
- 门襟里：max_dev_at=[517,1088] = apex（retest:983-985），2.190384 确为 apex 值。
- 重测脚本只落盘 span 级 `max/p95/mean/gt_1/gt_2/gt_5`（脚本 L134-144），**没有任何 apex 专项测量**。
- 因此「生产口径下 `_smooth_open(radius=9)` 在门襟 apex 处的偏差为 2.190384px（与 §2.2 的 2.085/2.190px 一致）」对门襟外不成立，且「一个数字同时与两个不同数字一致」本身自相矛盾。

**主会话处置**：已在 B0 §2.3b 更正（门襟外 max 在 `[252,192]` ≠ apex；仅门襟里 `[517,1088]` 恰为 apex；apex 专项生产口径测量待补）。

### NEW-4（P1）§2.4 口径表把 §2.2 错标为「生产」口径

- §2.2 的 `smooth_r9` 最大偏差 4.001033（`contour-path-trace:66`、`:139`）与重测 **guard=0** 值完全相同（retest:721、:995）；生产 guard=5 为 2.190384（retest:707、:981）。
- 故 §2.2 三输入对照与 §2.3 的 `_polyline_keep` apex 锚点 5.591/4.436px（`rootcause-confirm-8831.json:197`、`:227`）**全部是 guard=0 口径**，未在生产口径重测。
- §2.3「该结论不受 `endpoint_guard` 口径影响」目前是**推断**（推断本身成立：apex 在索引 688，远离 0..5 与 909..914），不是实测。

**主会话处置**：已在 B0 §2.4 更正口径表（§2.2/§2.3 标为 guard=0 非生产口径；§2.3 标明为推断而非实测）。

### NEW-5（P1）§4.1「各 region 最大偏差最小值 1.532206px」无产物，且与数据特征相悖

- `main()` 只写 `aggregate(buckets[...])`，`bucket_rows`（含每 region 的 `overall_max_px`）**未落盘**（脚本 L300-314）。该子结论不可复核 —— 正是 P1-8 的同类缺陷。
- 且数据特征与之相悖：`后片1-1` 的生产 span-max 为 **4.226051**（span 0，`raw_bulge_px=0.90885 ≤ 2` → `production_guard=0`，retest:4785-4800），与 guard0 完全相同；`后片1-1` 的 region-max 生产与 guard0 均为 4.226051。`1.532206` 在文件中出现 14 次，**全部是 span 级 max**（如 retest:4919、:5107、:5295…），而非 region 级 max。
- 「guard 口径确实改变结论」这一条目前只有分桶层面有产物支撑，region 层面无。

**主会话处置**：已在 B0 §4.1 撤回该条结论；并记入 errata `DEV-7`。

### NEW-6（P1）曲率分桶存在 wrap-around 与短 span 污染，§4.1 的桶归属不可靠

`curvature_chord`（脚本 L61-77）对**开区间 span** 使用 `np.roll(p, base)` / `np.roll(p, -base)`：

- span 首尾各 40 点（`CURV_BASE=40`）的曲率由**另一端点**混入；
- `n < 2*40+1 = 81` 的 span 直接返回全 0 曲率，全部落入「>2000px（近直）」桶。

而 §4.1 的两个最大离群恰好落在被污染区：后片1-19 的 4.432226px 在索引 **1292**（该 span 终点为 [1456,48]，retest:8463-8480），后片1-19 的 1.705918px 在索引 **6**（retest:8261）。因此「最大离群落在近直桶」「曲率收缩不足以解释」等结论的桶归属依据不成立。

**主会话处置**：已在 B0 §4.1 撤回依赖桶归属的结论；并记入 errata `DEV-6`。

### NEW-7（P1）B1 §4.1「机制与 A2 结构性互斥」被其自身引用的数据否证

报告称：「B ≤ `max_err=0.85` 时……apex **必被简化器忽略**」，并紧接着以「S_CORNER_90 的 `corner_apex_anchor_px` 在 B=0.25…2.0 上精确等于 0.25/0.5/…/2.0（锚点就是被钳制的 apex 点本身）」作为印证。二者互斥：

- 若 apex 被简化器忽略，最近锚点应远离 apex（如 baseline 5.474px、S_CORNER_20 的 2.001–3.008px）；实测 0.25/0.5/0.625/0.75/1.0/1.25/1.5 说明**锚点就落在距 apex B 处**，apex 未被忽略，且 B ≤ 1.5 时该样本**满足** A2。
- 「B > 0.85 时锚点位置偏差 ≥ B」被 S_CORNER_75 否证（实测 B−0.0692：0.180795/0.430795/0.555795/0.680795/0.930795/1.180795）。
- 因此「这是比 S_CORNER_20 失败更根本的证伪理由」不成立。数据的真实含义是**覆盖度不足**：S_CORNER_20/30 的 baseline apex 算子偏差 0.526/0.842px 已低于 `max_err=0.85`（json:21、:27），钳制在 apex 处无作用对象，残差由 `_polyline_keep` 步进粒度决定。

**主会话处置**：已在 B1 §4.1 撤回「结构性互斥」论证，改述为「覆盖度不足」；并记入 errata `DEV-3`。

### NEW-8（P2）§4.1「钳制无效属预期只对 B≥0.625 成立，对 B≤0.5 方向相反」的范围错误

B=0.5 时 20°=2.000237 **优于** baseline 2.000815、30°=1.209116 **优于** 1.429697；仅 B=0.25 时变差（3.007998 / 2.045635）。应改为「仅 B=0.25」。

**主会话处置**：已在 B1 §4.1 更正。

### NEW-9（P2）§四「全轮 A2 失败完全由 S_CORNER_20 单独决定」措辞越界

B=0.25（30° 2.046）与 B≥0.75（50° 2.259/3.215、60° 3.573、40° 2.117、75° 2.751）均有其他样本失败。该句仅在反事实意义（剔除 20° 后 B=0.5/0.625 可采纳，max 1.209/1.284 ≤ 1.5）成立，报告未如此表述。

**主会话处置**：已在 B1 §4.1 更正为反事实意义。

### NEW-10（P1）B1 §六.2 对 S_VALLEY 不触发 collapse 的机制解释错误，且暴露预注册偏离

- `run_newtask_b1_synthetic_errata1.py:77-86`：`valley_polygon(width, flank=700., depth=220., ...)`。窄边两侧斜边长 = √(700² + 440²) ≈ **826.8px ≥ `min_flank=500`**；`depth=220` 与 `min_flank` 无比较关系。故「窄条两侧 `depth=220 < min_flank=500`，四项触发条件不可能同时满足」不成立。
- 真正原因是该窄边为**外凸尖端**（宽顶窄底的梯形），`cross0*orientation<0 and cross1*orientation<0`（`curve_fit.py:320`）的 inward 条件为假。
- 另：`prereg-spec-v1.json:43` 规定 `S_VALLEY.flank_length_px=600`，脚本用 `flank=700`，属预注册偏离，未在 errata-1 记录。
- 该错误反而**加强** P0-3：S_VALLEY 家族的几何方向本身错误（建模的是外凸尖端而非内凹谷底），因此「U 底一类本轮完全未被检验」的结论虽对，但理由必须改写。

**主会话处置**：已在 B1 §六.2 更正机制解释；偏离记入 errata `DEV-1` / `DEV-2`。

### NEW-11（P2）重测脚本与生产的三处口径偏离未在报告中声明

1. `forced_folds=()` 硬编码（脚本 L113、:261）；生产在 `bridge_part_notches=True` 时传 `_protected_notch_boxes(binary)`（`curve_fit.py:706-710, 727`）。
2. `run_8831` 未走 `_merged_piece_alphas` / `min_piece` / `_is_paper_pattern` / `area < w*h*.95` 过滤（对照 `psd_import.py:393-411`），region 集合是生产超集（18 个，含「贴二维码 」「二维码」「定位点长」等）。
3. 只取最大外轮廓，忽略 hole 路径（`curve_fit.py:729-735`）。

对被引用的门襟（`part_bridges_notches=false`、`piece_count=1`）与前片（`hole=0`）无影响，但报告未声明这些偏离。

**主会话处置**：已记入 errata `DEV-5`。

### NEW-12（P2）`force_guard_support` / guard=9 分支在全部数据中从未触发

`"force_guard_support": true` 在 `production-caliber-retest.json` 中 0 次出现；报告 §4.1 声称已复刻该分支，但无数据可验证。另 §3.4「guard 带只保护 span 两端各 5 个点」不精确，实为各 **6** 点（索引 0..5 与 n-6..n-1）。

**主会话处置**：已在 B0 §3.4 更正「各 6 点」表述；guard=9 分支未触发一事记入本报告。

### NEW-13（P2）§4.1「最大离群贴近 crop 上边界 y=48」推断无支撑

y=48 不是 crop 边界（边界为 y=0）；且多个 region 的角点坐标同时出现 x=48 与 y=48（后片1-1 span0 start [48,131]、后片1-19 span1 end [48,4228]），更像 piece 边缘而非 crop 边界。该解释无产物支持。

**主会话处置**：已在 B0 §4.1 撤回该解释。

### NEW-14（P2）B1 报告 §3.3 仍照抄 artifact 的 `verdict` 字段

`synthetic-threshold-scan-errata1.json:1412` 仍为 `"verdict": "HYPOTHESIS_FALSIFIED"`；§六.1 的降级仅存在于报告叙述，未说明 artifact 机器字段未改。

**主会话处置**：已在 B1 §六.1 声明机器字段未改；记入 errata `DEV-4`。

### NEW-15（P2）B1 §六.1「与首轮 D2 同类」不严谨

冻结的 V1 门只要求 `apex_in_sharp_corners==false` 且 `apex_inside_span==true`（`prereg-spec-v1-errata-1.json:40`），本轮 7/7 全部满足（json:16-58）。本轮缺陷是**量级门缺失**，与 D2 的**结构门缺失**不同类。降级方向保守，可接受，但类比不成立。

**主会话处置**：已在 B1 §六.1 更正类比表述。

## 11. 第二轮总体判定

### **不批准**

理由：

1. **P0-1 未真正关闭**：guard 复刻忠实、§4.1 分桶表与数据一致，但 §3.4 的核心更正建立在 U 底左 apex 索引误判上（NEW-1），把首轮正确的判断改错；§2.3b、§3.4 均把 span 最大偏差当作 apex 偏差（NEW-3）；§4.1 的 region 级聚合结论无产物（NEW-5）；曲率分桶有污染（NEW-6）。
2. **P0-3 仍未关闭**，且 B1 对其的机制解释含事实错误（NEW-10）。
3. **P1-8 / P1-9 仅部分关闭**，且 P1-9 的口径表本身标错（NEW-4）。
4. **B1 新增的 §4.1「结构性互斥」论证被自身数据否证**（NEW-7），这是本轮最实质的新问题——它把一个覆盖度不足问题升格为「机制不可能」，若被采信会误导后续立项方向。

### 是否应停止

**停止 B1 候选线（阈值选择 → 实现 → 调参）—— 正确，应维持。**
依据可核验（`prereg-spec-v1.json:85-91` 三条 stop_conditions 同时命中），且首轮的「verdict 标签越界」已修正为更保守的表述。禁止路径（不得以结构性冲突或量级门为由收窄 A2、重跑选 B）已在 B1 §六.6 / §八 明示，应维持。

**但 B0 根因诊断不得结案，应继续只读诊断。** 本轮修订未达到首轮提出的结案前提：

- U 底：apex 在生产口径下**受 guard 保护、不被平滑**，12.392664px 是 collapse 造成的 38px 序列跳变在侧壁上的放大 —— 根因链需按此重写（当前 §3.4 的归因错误）。
- 门襟：apex 处生产偏差需**专项重测**（脚本当前不落盘 apex 值），`_polyline_keep` 的 5.591/4.436px 需在 guard=5 下重测。
- 弧线：根因仍未确定；且桶归属受 wrap-around 污染，需先修正曲率计算（对开区间 span 禁用 `np.roll`）与短 span 处理，再重做聚合。
- 需补落盘 per-region 的 `overall_max_px`，使「region 最大偏差最小值」类结论可复核。

### 回到用户裁决的事项清单 —— **不完整，需补**

B1 §六.5 现有 4 项（V1 量级门、假设范围收窄、U 底单独预注册、结构互斥另立假设）方向正确，但缺：

1. **是否先修正 B0 §3.4 的 apex 归因错误**（U 底两 apex 在 guard 带内，`_smooth_open` 在生产中不作用于 apex；U 底根因链应改为 collapse → 38px 跳变 → 侧壁平滑放大）。
2. **是否先修正重测脚本的三处测量缺陷**（曲率 wrap-around、短 span 归零、缺 apex 专项测量与 per-region 落盘），再重做 §4.1 聚合。
3. **是否接受「S_VALLEY 家族几何方向错误（外凸尖端而非内凹谷底）」这一事实**，并据此重新设计 U 底合成样本（触发条件须含 inward 符号条件与 `min_flank=500`）。
4. **是否撤回 B1 §4.1「机制与 A2 结构互斥」结论**（被 S_CORNER_90 锚点 = B 的数据否证），改述为「覆盖度不足：S_CORNER_20/30 的 baseline apex 算子偏差已低于 `max_err=0.85`」。
5. **是否记录 `S_VALLEY.flank_length_px` 预注册偏离（spec 600 vs 脚本 700）**并纳入 errata。

## 12. 全文结论（签署）

**两轮评审均判定「不批准」。**

- 第一轮：3 项 P0 + 9 项 P1 + 8 项 P2。核心是测量口径错误、机制自检不足、判别力不足、结论越界、证据与结论不匹配。
- 第二轮：P0-2 / P1-2 / P1-4 / P1-5 / P1-6 / P1-7 已关闭；P0-1 / P1-1 / P1-3 / P1-8 / P1-9 部分关闭；
  P0-3 仍未关闭；新发现 NEW-1（P0）+ NEW-2…NEW-15（7 项 P1 + 7 项 P2）。
- **停止 B1 候选线正确且应维持**；**B0 根因诊断不得结案**，须先完成第二轮列出的只读诊断补齐。
- 两轮评审均在上下文隔离条件下执行，只读，未修改任何文件。

**签名行：Round-B0 isolated Critic (r1 + r2): NOT APPROVED** — B0 根因诊断不得结案；
B1 候选线停止正确应维持；P0-3 仍未关闭；P0-1 / P1-1 / P1-3 / P1-8 / P1-9 部分关闭；
NEW-1（P0）已在被评审报告中撤回重写，待第三轮复审确认。

---

报告文件 hash（self_sha256，约定同 a0-threshold-freeze.json：对本行之前全部文件字节计算）：5f4bbc753f68d42ab463d4511365a494d02251d427e0ebac326498c4119257fe

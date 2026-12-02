# 本轮改动说明（P-09 第六轮 · 拐角加点）

> 本文件是**提议者自述**，按对抗性评审纪律，攻击者与裁决者不读取本文件。

## 用户反馈与诊断

用户给两张 Photoshop 放大截图，指出「很多拐角这里还是出现问题」，建议「角那里增加点，看看怎么优化完善」。放大后确认：黑色描边带沿原始白片角（圆角/钝角）走，蓝色工具路径只用 1–2 个锚点直连，把角顶削平，红箭头指被切掉的角。

量测口径：把钢笔多边形填充，取「白片 alpha 落在钢笔之外」的像素，读其到钢笔填充的最大距离；只在真角邻域内统计。**本轮新增权威口径** `validate-corner-bidirectional-2026-12-01.py`：before/after 都由同一个真实 `read_regions` 产出（before 用 monkeypatch 把新函数置为 no-op），并用同一组 `sx/sy` 缩放反推回图层 alpha 的 crop 帧，消除口径不对称。

## 第一轮实现 → 独立攻击者评审 → 重写

第一轮实现（`measure-baseline-2026-12-01.json` / `regression-baseline-2026-12-01.json` 为其证据快照）：在真角 ±40px 圆邻域内找「白片露出钢笔外」的连通域，把露出最远点映射到白片边界，向造成切角的弦插入零手柄锚点；用 3.5px 外弓软护栏换取角修复。

独立攻击者产出 `critic.json` 8 条 findings（P1×1、P2×3、P3×4），其中 P1 为**阻断**：`pen_out_max 2.01→3.31px`、`pen_out_gt_1 297→338`，宣称的「向内切改善」与恶化的「向外鼓」落在两套度量里，且恶化方向无测试护栏。

按攻击者证据重写 `reinforce_corner_anchors` 为两阶段算法：

- **Stage A（补角点）**：在角部内切 pocket 的最远白片边界处补角点，并要求 trial 后该 pocket 确实缩小（净改善守卫）。
- **Stage B（拉回外弓）**：检查短弦是否向白片外弓；若超过 `max_outward`，沿白片边界补 relay knot 把路径拉回来，且拆出的两段不得比原弦更外弓。
- `max_outward` 由 `2.` 收紧到 `1.`：诊断显示 `2.` 时 1.6px 外弓不触发 Stage B，`1.` 时合成角 `path_outward_error` 由 1.612 降到 0.688，`exposed_peak` 仍只有 1.0px；再收紧到 0.1 不再改善，只多插点，故 0.688px 为栅格化残差下限。
- 去重由「按 chord index」改为「按弦上参数位置 `(k, round(t,2))`」，允许同一条长边补多个角；`corner_radius` 40→28；`rounds` 3→5、`max_inserts` 16→24。
- 新增 `unchanged(p)`：所有早退/成功路径统一返回副本并 `round(5)`，消除返回别名与 round 不一致。
- `boundary_target`：`DIST_LABEL_PIXEL` 给的是 DT 意义最近而非欧氏最近，在 3px 窗口内做欧氏最近边界像素复核。
- `white` 口径统一：bool 掩码直接使用；0-255 alpha 用 `>127` 二值化，与 `mask_paths` / `snap_outlying_anchors` 一致（原 `>0` 会把 1..127 半透明边缘算作实心）。docstring 同步改写。

接线不变：`psd_import.py` 在 `read_regions` 两个 alpha 分支里，均在 `_prune_redundant_anchors` **之后**、`_scale_paths` **之前**调用（剪枝在前是为了新点不被删；缩放前是为了 1px 阈值仍对应真实图层 alpha 像素）。

## 改后证据（最终代码，`bidirectional.json`，同口径同进程）

| 文件 | `corners_gt_3` | `max_corner_peak` | `pen_out_max` | `pen_out_gt_1` | 锚点 |
|---|---|---|---|---|---|
| XS (978841) | 26 → **0** | 6.32 → **3.0** | 2.01 → **2.01** | 297 → 316 | 459 → 481 |
| 2XL.psd | 2 → **0** | 5.83 → **2.83** | 10.56 → **10.56** | 297 → 298 | 747 → 756 |
| 54MB 拼版 (a9a4) | 0 → 0 | 2.0 → 2.0 | 1.44 → **1.44** | 326 → 326 | 553 → **553（零加点）** |

- 顺滑度/贴边：`anchor_out_gt_0_5=0`、`duplicates=0`、`stair_edges=0`、`near`/`half_steps` 不变，三份样张全部保持。
- `pen_out_max` 三份样张**零增长**（第一轮 P1 的 2.01→3.31 已消除）。`pen_out_gt_1` 的 +19/+1 来自锚点增加后更多采样点落在既有 >1px 桥接区，最大外偏未上升，非方向性劣化。
- 合成角 fixture：`path_outward_error` 重写前第一轮 1.612 → 当前 **0.688px**（<1px 栅格容差），已由单测 `<=1.0` 锁定。
- **CRITIC-CORNER-004 左袖-XS「恶化」是量测伪影**：原 `measure.json` 的 `before` 是模拟链路（crop 坐标、未缩放、43 锚点），`after` 是真实导出再反推（`sx≈0.65`、51 锚点），口径不对称。同口径复测左袖-XS before/after 完全相同（`gt1.5=5, max=2.24, anchors=51`），重写版在这片上**零改动**。`measure.json` / `regression.json` 仍保留为第一轮口径记录，其原始快照归档为 `*-baseline-2026-12-01.json`。

## 测试（可复跑）

- `test_psd_contour_regression.py`：`CornerReinforcementTests` 从 3 项扩到 4 项，补上双向断言（`_max_outward` / `path_outward_error`）、no-op sanity（负向用例同时断言真实函数能修切角）、带真实外向暴露的 hole fixture + `_guard_off()` mutant 检测、同一长弦 3 个真角的回归用例。全文件 20 项 `OK`。
- `test_pattern_notches.py` 19 项 + `test_auto_psd.py` 10 项 `OK`；P-09 相关共 49 项干净进程通过。
- `validate-corner-mutants-2026-12-01.py`：no-op 实现让 4 个用例全部失败；关闭 hole 守卫、把 `max_outward` 放松回 2.0（P1 回归）、退回按弦去重（003 回归）、移除净改善或 `max_peak` 守卫，均触发失败。证明测试非空、护栏真实生效。
- 全库 176 项中有 5–6 项失败，均在 `test_model_package` / `test_semantic_session` / `test_training_loss`（缺 torch 等依赖）与 `test_candidate_worker` / `test_runtime`（子进程/服务并发不稳定）；这些模块不 import `psd_import` / `curve_fit` / `read_regions`，与本轮改动无关。

## 已知限制（如实记录，不自行签字）

- 合成角 fixture 仍有 **0.688px 栅格级向外残差**（补角顶后新斜弦与栅格多边形边界的固有差异），不是零偏差。算法常量 `max_outward=1.`、`min_peak=1.5`、`max_peak=8.`、`corner_radius=28.` 都是实现护栏，**不是业务公差**；按 `spec/生产文件验收标准-2026-12-01.md` Q12（边角超出/贴边的度量方法、样本、公差、责任人未定）与 Q14/Q18（小缺口与必须保留的尖角/片内孔样例未定），这些必须由业务裁决，本轮不擅自写成验收标准，已登记任务板待确认区。
- `corner_mask` 仍是「真角圆邻域并集」，相邻角间距小于 2×半径时会连片（`_critic_geom5.py` J3：两角相距 30px、r=40 时覆盖 110px 跨度）。40→28 已缓解，但未改为局部弧长窗口 + bridge/notch 保护掩码，因为「哪些缺口应顺过」属 Q14/Q18 未决业务样例，按 AGENTS.md 不单方面裁掉业务未决问题。
- `pen_out_gt_1` 小幅上升（XS +19、2XL +1）；`pen_out_max` 未上升、新锚点全部在白片内 0.49px。
- 剩余 `corners_gt_1_5` 的角（XS 18、2XL 10）峰值 2.0–3.0px，多为栅格角簇与 bbox 裁切边；`max_peak`/`max_inserts` 护栏会主动放弃一部分以避免锚点膨胀。
- TIF 走 `detect_flat_pattern → mask_paths` 独立链路，不经 `read_regions` 的 alpha 分支，本轮不影响 TIF。
- `spec` 明确「本文不能当作 P-09 完成线」。Q9（用户 Photoshop 复看导出图）仍未关闭；P-09 状态保持「待验证」。
- 8765 服务当前 `HTTP 200`，但进程仍加载旧模块；按 `src/plugin-service/README.md`，新代码需重启服务后生效，且不得与旧工坊同时占用 8765。本轮未重启（并行工作流正在改 `server.py` / `ai_cutline*`，重启会加载半成品），也未 `git add` / 未提交、未改 `contracts/`、`manifest.yaml`、`docs/01-需求/`、既有 `reviews/`、任务板状态。

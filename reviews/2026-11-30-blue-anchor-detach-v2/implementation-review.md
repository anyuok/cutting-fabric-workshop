# 已实施代码变更复核（独立 Critic，2026-11-30）

身份：`critic-implementation-review-2026-11-30`。本轮是对已实施 `git diff` 的复核，不是自我评审。
范围：`critic.json` 仍 open 的 F-01、F-05、F-06、F-07。结论：**四条均仍 open**，未改 status；未改 src/、任务板、`reviews/2026-11-30-stroke-outset/`，未 git add。

## 结论摘要

| Finding | 原级别 | 实施后判定 | 理由 |
|---|---|---|---|
| F-01 | P1 | **open** | 实施后到 bridged 边界的锚点级 p95≤1、>3px=0，但左袖曲线级仍有 1 个 4.123px 采样；到原始 alpha 的锚点级 p95 仍是 4.133/6.389、>3px=4/6，与变更前一致。新测试把门槛降为锚点 p95≤3 且不再要求 >3px=0。 |
| F-05 | P1 | **open** | `snap_outlying_anchors` 目标边界确为 bridged RETR_EXTERNAL，但它遍历 `mask_paths` 返回的**全部** path，未按响应声称排除内孔；真实函数调用把含孔图形的孔锚点 (106,72) 投到外边界 (106,20)，28 个孔锚点全被移动。 |
| F-06 | P2 | **open** | 取消 dedupe/插角属实，锚点数保持 83/50/70/4；但 `cv2.approxPolyDP(eps=2.0)` 真值 71/50/58 个角中，距锚点 ≤3px 的仅 21/13/14，未覆盖 50/37/44，且实施后的测试**没有任何真角覆盖断言**。 |
| F-07 | P1 | **open**，建议 `accepted_risk` 但须人工签字 | `git diff -- reviews/2026-11-30-stroke-outset/critic.json` 为空，两条仍 `status: open`（:12,:24）；`output/user-decision-2026-11-30.md` 无 accepted_risk 四要素，无 approvedBy/approvalEvidence/mitigation/rollbackPlan。 |

## 实际运行命令与结果

1. `git diff --stat`：
   - `curve_fit.py` +50、`psd_import.py` 12 行变更、`test_pattern_notches.py` +36、`test_psd_contour_regression.py` 73 行变更。
2. `git diff -- src/plugin-service/app/curve_fit.py`：
   - 新增 `snap_outlying_anchors`（:657-706）：bridged + RETR_EXTERNAL 目标；`shift` 为 padded 坐标差，作用于未 padded 结点后三对坐标同步归零；返回 `(result, snapped)`；**对所有 path 循环，无孔/外轮廓判别**。
3. `git diff -- src/plugin-service/app/psd_import.py`：
   - :10 导入 snap；:185 删除 `outer_stroke`；:190/:199 改为 `mask_paths(piece,1.)` / `mask_paths(crop,1.)` 并直接把返回值（含潜在孔 path）传给 snap；`_layer_outer_stroke_width` 只保留定义。
4. `git diff -- src/plugin-service/tests/test_psd_contour_regression.py`：
   - 前片测试保留 V 尖稀疏、帧边与 `_dense_pen_points` 曲线 DT；新阈值 p95≤2、锚点 deviation>3 计数 0。
   - 新增 `test_exported_layer_paths_hug_white_alpha_edge` **只采样锚点**（`nodes[:,:2]`），阈值 p95≤3，无 `>3px=0`，无真角覆盖断言。
5. 完整测试命令（仓库 `src/plugin-service` 下）：
   ```
   ./.venv/Scripts/python.exe -m unittest tests.test_auto_psd tests.test_psd_import tests.test_psd_source_export tests.test_pattern_notches tests.test_psd_contour_regression
   ```
   - 退出码 **0**，`Ran 50 tests`，`OK`。测试通过不等于上述 finding 关闭（门槛被放宽、孔/真角场景未被覆盖）。
6. 独立量测脚本：`output/critic-impl-measure-2026-11-30.py`（输出 `output/critic-impl-measure-2026-11-30.json`），用已实施的 `read_regions` 路径、12 点/段贝塞尔采样、图层局部帧 48px padding DT。

## 量测数字（实施后，图层局部帧）

| 裁片 | 锚点 | 到 bridged 锚点 p95/max/>3px | 到 bridged 曲线 p95/max/>3px | 到原始 alpha 锚点 p95/max/>3px | 旧外推 11.1111 曲线到 bridged 中位/p95 | eps=2 真角 覆盖/总数 |
|---|---:|---|---|---|---|---|
| 前片-XS | 83 | 1.0/1.0/0 | 1.0/2.0/0 | 1.0/1.0/0 | 10.77/11.705 | 21/71 |
| 贴布-XS | 4 | 0/0/0 | 0/0/0 | 0/0/0 | 10.368/11.0 | 4/4 |
| 左袖-XS | 50 | 0/1.0/0 | 1.0/**4.123/1** | **4.133/6.325/4** | 10.63/11.045 | 13/50 |
| 后片-XS | 70 | 1.0/2.0/0 | 1.0/2.828/0 | **6.389/11.18/6** | 10.77/11.045 | 14/58 |

- 对照：未 snap 的默认参数 `mask_paths(alpha,1.)` 到原始 alpha 曲线 p95 为 1.0/0/4.0/5.385（前片/贴布/左袖/后片），与变更前量测一致——代码改动没有改变默认参数在原始 alpha 口径下的超标事实。
- 孔路径直接调用：`snap_outlying_anchors(mask_paths(m,1.,bridge_notches=False), m)`，矩形+圆孔得 2 条 path（4/28 锚点），孔锚点 `[106.,72.]` → `[106.,20.]`，`snapped total 28`。
- 治理：`git diff -- reviews/2026-11-30-stroke-outset/critic.json` 无输出；该文件 :12/:24 仍 `status: open`；`output/user-decision-2026-11-30.md:12` 只说裁决不等于 fixed。

## 各 finding 复核细目

### F-01 open
- 已修复部分：锚点级到 bridged 边界全部达标（p95≤1、>3px=0）；前片、贴布、后片曲线级达标；旧外推 11.1111 的约 11px 脱离被消除。
- 未修复部分：左袖曲线级 1 个 4.123px 采样仍在（与第 2 轮 4.0px 同源，脚本坐标换算后为 4.123），不满足第 2 轮接受的“>3px=0”；原始 alpha 锚点口径 p95 4.133/6.389 未变化。新测试 `test_exported_layer_paths_hug_white_alpha_edge` 仅断言锚点 p95≤3，**不覆盖该曲线采样**，故测试通过不能关闭 F-01。
- 缺：左袖曲线级 >3px=0 的实现，或人工书面裁决明确把验收口径固定为“bridged 边界锚点 p95≤3”并接受 4.123px 残差。

### F-05 open
- 已修复部分：目标边界确实是 `_bridge_small_edge_notches` + `cv2.RETR_EXTERNAL`，桥接缺口壁不再是目标；前片 snap 1 点后到 bridged 曲线 >3px 由 12 降为 0，未观察到拉回缺口。
- 未修复部分：`snap_outlying_anchors` 按 path 全量处理；`psd_import.py:190/199` 把 `mask_paths` 的完整返回值传入，孔 path 会被投到外部白片边界。真实函数调用已复现孔锚点 (106,72)→(106,20)，28/28 被移动。XS 四个样本都没有孔，因此现有测试无法发现。
- 缺：在 `snap_outlying_anchors` 或调用处只处理外轮廓（或按 path 提供各自的目标边界），并补一条含孔图形回归测试。

### F-06 open
- 已修复部分：不再删点/插角，锚点数保持 83/50/70/4，第 1 轮的“1px 相邻段”与“dedupe 手柄翻转”机制已不存在，贴布真角 4/4 覆盖。
- 未修复部分：第 2 轮接受的独立真值 `approxPolyDP(eps=2.0)` 在三个大片上只有 21/71、13/50、14/58 个角在锚点 3px 内；实施后的测试文件没有任何 `corner coverage` 断言，因此“真角/V 尖保留”没有可证伪的验收点。
- 缺：固定真角语义（eps 或更严格的转角过滤）使断言可通过，或提供用户真角真值（34/28/34）并验证覆盖率；不得用同一轮廓近似既当真值又当被评判对象而不设阈值。

### F-07 open（建议 accepted_risk，须人工签字）
- 治理缺口仍在：旧两条 P1 未关闭，无人工书面 accepted_risk；按 `AGENTS.md:32`、`SKILL.md:60`、`contracts/review-findings.schema.json:31-33`，需人工写 `status=accepted_risk` 并填 `approvedBy`、`approvalEvidence`、`mitigation`、`rollbackPlan`，否则不得宣称历史评审关闭，也不得据此进入实现阶段。
- 本 Critic 不代签。

## 未验证项

1. 未验证 Photoshop 导出回读闭环（`test_exported_layer_paths_hug_white_alpha_edge` 只校验 `read_regions` 路径，未真正导出/打开 PSD）。
2. 未验证 3XL 或其它 PSD 的孔/多连通域图层；含孔失败输入为合成掩膜。
3. 未验证左袖 4.123px 残差在裁剪 `FIT_PAD=48` 之外是否消失（第 2 轮已确认其在裁剪内）。
4. 未验证 `_merged_piece_alphas` 多片路径下 snap 的掩码坐标对齐（:190 使用 piece 局部 mask，理论一致但未实测多片样本）。
5. 未做视觉/生产效果主观验收；本轮只做确定性数字量测。
6. 未再次生成 `report.md`；但追加 note 后实跑 `node scripts/adversarial-review.mjs --critic reviews/2026-11-30-blue-anchor-detach-v2/critic.json --proposer reviews/2026-11-30-blue-anchor-detach-v2/proposer.json --out output/critic-impl-gate.txt`，输出 `[BLOCK]`、exit=1，阻塞项仍为 F-01/F-05/F-07。四条 open 状态未变。

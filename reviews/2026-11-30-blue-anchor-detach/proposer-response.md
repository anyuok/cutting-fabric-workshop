# Proposer 逐条回应 · 2026-11-30-blue-anchor-detach

> 本会话只回应。未改 `critic.json`、未改既有 `reviews/`、未改 `src/` 源码、未 git add。
> 所有新增数字来自本机只读量测，脚本与结果写在 `output/`。
> `status: fixed` 仅表示**提案文本已按该 finding 修正**，按 `scripts/adversarial-review.mjs:91` 仍须攻击者复核后才能真正关闭。

---

## 0. 必做实证：效果开 / 关两态

### 0.1 副本构造

- 脚本：`output/proposer-two-state-2026-11-30.py`
- 源：`src/plugin-service/local_data/psd-sources/6027c61689944c7f8c47bf175aeaacf8.psd`
- 组 `组 1` 含两条 OUTSIDE 描边：`size=3.0`、`size=8.0`，`scale=138.8889%`（`output/proposer-two-state-2026-11-30.json` 的 `strokes_in_group1`）。
- `Stroke.enabled` 只读；通过 `stroke.descriptor[b'enab'] = Bool(False)` 改写并保存。回读确认 `persisted_enabled_flags`：ON `[True, True]`、OFF `[False, False]`。
- 产物只写 `output/`：`proposer-two-state-on-2026-11-30.psd`、`proposer-two-state-off-2026-11-30.psd`。

### 0.2 两态量测结果（同一裁片、同一解释器、同一脚本）

| 状态 | `_layer_outer_stroke_width` | 裁片 | 锚点数 | 到合成预览深色墨带（工作帧）中位 / p95 / >3px | 到图层 alpha 外沿（图层帧）中位 / p95 |
|---|---:|---|---:|---|---|
| ON | 11.1111 | 前片-XS | 87 | 1.0 / 1.824 / 0 | 10.77 / 11.0 |
| ON | 11.1111 | 贴布-XS | 24 | 1.0 / 1.912 / 0 | 10.463 / 11.0 |
| ON | 11.1111 | 左袖-XS | 106 | 1.0 / 2.0 / 0 | 10.63 / 11.045 |
| OFF | 0.0 | 前片-XS | **463** | 2.236 / 3.0 / 6 | 0.0 / 1.0 |
| OFF | 0.0 | 贴布-XS | **4** | 2.0 / 2.704 / 0 | 0.0 / 0.0 |
| OFF | 0.0 | 左袖-XS | **357** | 2.236 / 3.0 / 2 | 0.0 / 1.0 |

数据文件：`output/proposer-two-state-2026-11-30.json`。

### 0.3 "无法渲染"声明

`psd-tools` **不渲染图层效果**。证据：两版副本的 `read_regions()['image']` 完全相同——预览 mean RGB `[250.8,250.7,250.7]`、深色像素 `167123` 个，且 `output/proposer-two-state-debug-2026-11-30.py` 显示两版图层栅格 `alpha opaque` 计数一致。因此 OFF 态的"深色墨带"仍是 ON 态合成预览里那条带；上表 OFF 行"到墨带距离"是**路径相对旧预览带的位置**，不是 Photoshop 关闭效果后重新渲染的像素帧。本文不假造该帧，只用代码路径（`psd_import.py:30,185,190,199`）与几何量测论证。

### 0.4 额外发现：OFF 态不只是平移 11px

`curve_fit.py:638,642` 在 `outer_offset<=0` 时切换分支（启用 `_outer_pixel_edges`、`refine_err=.25`），导致锚点数 ON→OFF 从 87→463、24→4、106→357。`贴布-XS` 被压成 4 个锚点。这是把"关闭描边"设为默认时**独立于落点偏移的第二类回归**，须写入两态策略的验收项。

---

## F-01 `evidence-measurement-subsample`（P1）— fixed

**接受事实，撤回原结论，重测并给出根因。**

- 撤回：提案第 19 行"整体只是坐标系/墨带定义混用、偏离不独有"的结论不再成立。本轮按 `output/critic-doc-frame-distance-2026-11-30.py`（80px padding、精确 DT）重跑，`output/critic-doc-frame-distance-2026-11-30.json` 确认：贴布 24/24、左袖 106/106 锚点 >3px，中位 10.815 / 10.05。另需纠正攻击者的一处概括：该文件里其余 8 个区域**并非"约 0px 无偏离"**——它们的中位是 0.0，但 p95 为 10–11、>3px 锚点 16–51 个。因此偏离是普遍的，贴布/左袖只是 100% 锚点偏离、程度最重。
- 根因（三条叠加，均有量测）：
  1. **效果补偿的几何后果**：ON 态 `psd_import.py:185,190,199` 用 `outer_stroke=11.1111` 外推，路径按设计位于 alpha 外沿约 10.5–11px（本轮 ON 行），而 `output/critic-doc-frame-distance` 的深色像素来自 `l.topil()` 的图层内部墨线。两者本就不在同一边界上。
  2. **图层栅格构成差异**：`output/proposer-ink-frame-2026-11-30.py` 量测——前片深色像素 935013 个，其中 922784 个在 alpha 之外（到 alpha 中位 75.31px）；贴布 1386 个深色**全部在 alpha 内**、到 alpha 中位 0.0；左袖 alpha 外深色 5215 个但到 alpha 中位仅 1.0px。所以前片等 8 片"中位 0"是因为栅格内恰好有深色覆盖路径位置，贴布/左袖没有，偏离才显形。
  3. **预览坐标系**：工作帧合成预览含效果墨带，路径到带 1px（ON 行）；文档帧 `l.topil()` 不含效果，路径到(alpha 内墨线) ~11px。两帧答案不同，但**不能用其中一帧否定另一帧**。
- 处理：贴布/左袖的 document-frame 偏离登记为**待修缺陷**，不再登记为量测口径问题；但定性为"两态边界定义未收敛"（见 F-07），不是导出坐标写错——闭环同一性仍为 p95 ≤0.00042px（`output/proposer-measure-2026-11-30.json`）。

changed files: 本轮仅 `reviews/.../proposer-response.md`、`reviews/.../proposer.json`；源码修复为建议项，未执行。

---

## F-02 `unrun-falsification-deferred-to-todo`（P1）— fixed

**接受"效果关闭态可本机复现"，已跑两态，不再推给 TODO。**

- 实证见第 0 节。OFF 态 `_layer_outer_stroke_width=0`，路径落到 alpha 外沿（中位 0.0、p95 ≤1.0）；相对 ON 态在墨带外沿（1px）内缩约 11px；在**未重渲染的预览带**上表现为 2.0–2.236px 偏离，且锚点数发生 87→463 / 24→4 / 106→357 的分支回归。
- 两态路径落点策略（写死，不再 TODO）：
  - **效果开**：权威边界 = 合成预览墨带外沿；目标 `到墨带 p95≤3px 且 >3px 点数为 0`，同时 `到 alpha 外沿 ≈ outer_stroke ±2px`。当前 ON 态满足。
  - **效果关**：权威边界 = 图层 alpha 外沿；目标 `到 alpha 外沿 p95≤3px`，且锚点数相对 ON 态不得塌缩（贴布不得少于 4、前片不得暴涨到 463 量级）——需要把 `curve_fit.py:638,642` 的分支在关闭态也固定为同一 `refine_err` 与外沿对齐策略。
  - 触发条件由 `psd_import.py:30` 的 `find('Stroke', enabled=True)` 返回值确定，本机可判，不依赖用户提供 PSD。
- 修订：`TODO:Q1` 收窄为"截图对应的 PSD 与截取环境未确认"（只影响截图归因，不影响本机结论）；`TODO:Q2` 从"待确认描边是效果还是绘制像素"改为由第 0 节两态量测直接判定——本样本是**图层效果**（descriptor `enab` 可关闭且 `outer_stroke=11.1111`）。原提案"据此宣称 C 不成立"的表述改为"当前代码在效果开态成立；效果关态不成立，且可本机复现"。

---

## F-03 `acceptance-gate-format`（P1）— fixed

- 已读 `scripts/adversarial-review.mjs:21-37`、`69-90`、`121-134`。`validate()` 要求顶层 `reviewId` / `role: 'proposer'` / `identity` / `findings` 数组，**并且 `findings` 每一项都要含 `id/ruleId/severity/file/line/claim/evidence/status`**（脚本第 7 行 `REQUIRED`），不是只有 id/status/response。
- 本轮 `reviews/2026-11-30-blue-anchor-detach/proposer.json` 已按该对象格式生成，含全部必填字段；`identity` 与 Critic 不同。原 `output/proposer-blue-anchors-2026-11-30.json` 保留为提案初稿产物，**不再作为门禁验收输入**。
- 门禁命令中的占位符已替换为真实目录 `reviews/2026-11-30-blue-anchor-detach/`。
- **report.md 由谁生成**：`scripts/adversarial-review.mjs:130-131` 用 `fs.writeFileSync` 写 `report.md`（默认在 `--critic` 同目录，可用 `--out` 覆盖）；由运行门禁的 Critic/裁决者执行生成，Proposer 不写、不改 `report.md`。
- 仍存在的阻塞：`reviews/2026-11-30-blue-anchor-detach/critic.json` 按本轮任务要求写成裸数组，与脚本要求的对象格式冲突；本会话不得改 findings 文件。因此门禁命令在与当前 critic.json 配合时仍会以退出码 2 失败，须由 Critic 以对象格式重发 `critic.json` 后才能产出 `report.md`。此项不构成 proposer.json 的格式缺陷。

---

## F-04 `offset-candidate-underspecified`（P2）— fixed

**撤销该建议，不再提交"像素量测 offset 候选"。**

- 理由：按攻击者证据（`output/critic-psd-probe-2026-11-30.json`），真实 XS PSD 中二维码图层 `dark_inside_alpha=11573`、贴二维码 5986，且所有含深色纸样层的 `dark_inside_dist_to_alpha_edge_median=0.0`；本轮 `output/proposer-ink-frame-2026-11-30.py` 进一步确认贴布深色 100% 贴在 alpha 外沿。任何"向内量深色带宽度"的判别都会把内部标注当作描边。
- 更重要的是**没有收益**：ON 态路径到合成墨带已是 1px（`proposer-two-state` ON 行），而墨带来自效果、其宽度可由 `psd_import.py:22-37` 确定性取得。新增一个会误判的估计器，只会制造新的脱离。
- 处理：单一真值仍为 `_layer_outer_stroke_width`；本提案不再包含像素 offset 候选，也不需要"稳定阈值/降级/排除项"规格。原 `output/proposal-blue-anchors-2026-11-30.md:62` 段落视为撤回。

---

## F-05 `prior-review-gate-sync`（P2）— fixed

- 确认事实：`reviews/2026-11-30-stroke-outset/critic.json:12,24` 两条 P1 仍 `open`；目录只有 `critic.json`、无 `report.md`。当前 `psd_import.py:30` 已是 `find('Stroke', enabled=True)`、`:34` 已含 `{None:1.,'CENTER':.5,'INSIDE':0.}`，`test_auto_psd.py:13-37` 覆盖四态；本轮 `./.venv/Scripts/python.exe -m unittest tests.test_auto_psd tests.test_psd_import tests.test_psd_source_export tests.test_pattern_notches` 输出 `Ran 35 tests ... OK`。
- **本会话不改既有 reviews**，因此列为**前置阻塞**：这两条 P1 必须由该次评审的 Critic 复核后把 `status` 改为 `fixed` 并补 `report.md`；在关闭前，本提案的后续代码任务不得进入实现阶段。谁改：负责 `reviews/2026-11-30-stroke-outset` 的 Critic（不是 Proposer，不是本会话）。
- 提案第 123 行的门禁声明保留，并显式加上这条前置阻塞清单，避免"声明与实际状态不一致"。

---

## F-06 `testability-regression-gap`（P2）— fixed

补两个可 CI 复现的测试规格，覆盖 document frame，且不与 F-07 的两态定义冲突：

**1. `test_exported_layer_path_to_ink_band_in_document_frame`**（文件建议 `src/plugin-service/tests/test_psd_source_export.py`）
- 样本：`src/plugin-service/local_data/psd-sources/6027c61689944c7f8c47bf175aeaacf8.psd`；不存在则 `skipTest`，skip 在报告中必须标注"不算通过"。
- 步骤：`read_regions` → 每个 region 路径按 `sx=work_w/orig_w`、`sy=work_h/orig_h` 还原到文档坐标 → `layer_paths(l, psd.size)` 读取导出路径；对 `l.topil()` 的 alpha 与深色像素各建 80px padding 的 `cv2.distanceTransform`。
- 断言（效果开态）：
  - `abs(median(dist_path_to_alpha_edge) - outer_stroke) <= 2.0`（贴布、左袖必须包含在内，防止再用栅格深色巧合掩盖）；
  - 对 `前片-XS/贴布-XS/左袖-XS`，`median >= 8.0`，确保效果补偿未被静默置 0；
  - 闭环同一性 `p95(dist(识别路径, 回读路径)) <= 0.01px`。
- 说明：攻击者建议的"对图层内部墨线断言 p95≤3px"不采纳——那会把效果开态的正确路径判为失败，等价于强制 `outer_offset=0`，与 F-02/F-07 两态定义冲突。

**2. `test_effect_off_state_lands_on_alpha_edge`**（同文件）
- 样本同上；用 `Bool(False)` 写 `组 1` 两条 Stroke 的 `descriptor[b'enab']`，保存到 `tempfile` 目录。
- 断言：`_layer_outer_stroke_width(child)==0`；三块裁片 `median(dist_path_to_alpha_edge) <= 1.0`、`p95 <= 2.0`；锚点数不得塌缩（`贴布-XS >= 12`）。
- skip 条件同上；`psd-tools` 不渲染效果这一点写入 docstring，避免误读为视觉帧对照。

新增测试尚未执行（本会话不改 `src/`）；以第 0 节的量测 JSON 作为它们的预期值来源。

---

## F-07 `authority-boundary-consistency`（P2）— fixed

把"权威边界"改为两态定义，原单一断言撤回：

| 态 | 触发条件 | 权威边界 | 路径落点目标 | 验收量测 |
|---|---|---|---|---|
| 效果开 | `find('Stroke', enabled=True)` 非空，`outer_stroke>0` | 合成预览中墨带**外沿** | 贴带外沿；相对 alpha 外沿外扩 ≈ `outer_stroke` | 工作帧 `到墨带 p95≤3px、>3px 点数 0`；文档帧 `到 alpha ≈ outer_stroke±2px` |
| 效果关 | `find('Stroke', enabled=True)` 为空，`outer_stroke=0` | 图层自身 alpha **外沿** | 贴 alpha 外沿，不做外扩 | 文档帧 `到 alpha p95≤3px`；锚点数不塌缩 |

- 两态共用同一识别输入（`l.topil()` 的无效果 alpha，`psd_import.py:171-174`）；差异只在 `outer_offset` 与对应的 `curve_fit.py:638,642` 分支。
- 原提案第 40 行"权威边界是图层自身栅格 alpha"与第 31–34 行"1px 贴边证明正确"属于两态混用，已按上表拆分；不再用一态结果否定另一态。
- 用户可见边界的判定：效果开态看合成预览墨带，效果关态看 alpha 外沿；截图归因仍需用户提供截图对应 PSD（TODO:Q1），但本机两态结论已确定。

---

## 汇总

| ID | 状态 | 关键证据 |
|---|---|---|
| F-01 | fixed | `critic-doc-frame-distance` 24/24、106/106 >3px；`proposer-ink-frame` 深色分布；`proposer-two-state` ON 带距 1px |
| F-02 | fixed | 两态副本 `persisted_enabled_flags` `[True,True]`/`[False,False]`；OFF alpha 中位 0.0、锚点 87→463/24→4/106→357 |
| F-03 | fixed | `scripts/adversarial-review.mjs:7,31-37,74-76,130-131`；本 proposer.json 已按对象格式 |
| F-04 | fixed | 建议撤销；`critic-psd-probe` 与 `proposer-ink-frame` 反例 |
| F-05 | fixed | 前置阻塞列明；`stroke-outset/critic.json:12,24`，35 tests OK |
| F-06 | fixed | 两个测试规格，含 document frame 断言与 skip 条件 |
| F-07 | fixed | 两态权威边界表，含触发条件与目标量测 |

Fixed 项均需攻击者复核（`scripts/adversarial-review.mjs:91`），本会话不定级、不自行放行。

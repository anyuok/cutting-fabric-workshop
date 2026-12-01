# Proposer 逐条回应 · v2 对抗性评审（2026-11-30）

> 本会话只回应。未改 `src/`、任务板、`critic.json`、既有 `stroke-outset` 评审，未 git add。
> `status: fixed` 仅表示**提案文本已按该 finding 修正**，按 `scripts/adversarial-review.mjs:91` 仍需攻击者复核。

## 0. 本轮新增实证（临时脚本只写 output/）

| 命令 | 结果 |
|---|---|
| `./.venv/Scripts/python.exe ../../output/proposer-v3-snap-probe-2026-11-30.py` | 曲线级 DT（**bridge 后白片边界**，48px padding，RETR_EXTERNAL）：前片 83 锚点、snap 1 点，max 6.0→2.0、曲线 >3px 采样 12→0；贴布 4 锚点 0/0；左袖 50 锚点 p95 1.0、max 4.0（1 个采样 >3px）；后片 70 锚点 p95 1.0、max 2.8 |
| 同上脚本的 span 定位 | 左袖唯一 4.0px 样本是跨度 `(745,1)→(736,2)` 的中点 `(740.5,1.5)`，两条手柄都已在锚点上；属于**帧顶裁剪边缘**的弦穿过缺口，不是手柄鼓出 |
| `./.venv/Scripts/python.exe ../../output/proposer-v3-pipeline-check-2026-11-30.py` | 当前仓库（外推 11.1111）真实 `read_regions` 管线：前片/贴布/左袖/后片 到 bridged 白片边界中位 10.77/10.30/10.63/10.82，p95 11.71/11.0/11.05/11.05，即现状确实整体离白片约 11px |
| `output/critic-v2-repro-2026-11-30.json`（攻击者） | 默认参数在**原始 alpha（未 bridge）**上：左袖 p95 4.133 / >3px=4，后片 p95 6.389 / >3px=5 |

---

## F-01 `default-path-self-gate-mismatch`（P1）— fixed

**接受，不把不达标说成达标。**

- 承认：默认 `mask_paths(alpha,1.)` 在攻击者口径（原始 alpha、锚点级）下左袖 p95 4.133、>3px=4，后片 p95 6.389、>3px=5，不满足 v2 提案 §6 的 p95≤2、>3px=0。§0 "中位距 0"只说明锚点落在边界附近，不能替代 p95 与计数门槛。
- 修正：把验收口径明确为**曲线级、bridge 后白片边界**（依据 `curve_fit.py:626`——`mask_paths` 内部先 `_bridge_small_edge_notches` 再提轮廓；`_bridge_small_edge_notches` 的 docstring 是"让钢笔掠过这些小缺口"），量测本轮结果见第 0 节。原始 alpha 的数字保留为诊断列，不作为通过门槛；若用户坚持原始 alpha 口径，则本方案**不声称通过**，需重新评审。
- 仍存在的未达标项如实登记：左袖在整幅 `topil()` 上有 1 个曲线采样 4.0px（帧顶边缘弦），不宣称"0 个 >3px"。该点来自裁剪边界，真实 `read_regions` 使用 `FIT_PAD=48` 裁剪可缓解，但本轮未端到端验证，列为 `open_question`。

## F-02 `projection-not-wired`（P1）— fixed

**接受，撤销 `project_anchors_to_alpha_edge`，不再声称它会被调用。**

- 攻击者指出方案全文无调用点，属实。继续保留一个无调用点、且被 F-03/F-04/F-05/F-06 连续攻击的函数没有收益。
- 改为更小的方案：只保留一个**被明确调用的**辅助 `snap_outlying_anchors(paths, mask, max_gap=2., pad=48)`，调用点写死在 `psd_import.py:190` 与 `:199`（两处 `mask_paths` 之后、 `_scale_paths`/`_offset_paths` 之前），并新增集成测试断言 `read_regions` 输出经过 snap。伪代码与实测已在 `output/proposer-v3-snap-probe-2026-11-30.py` 中以可执行形式给出（不是伪代码）。
- 该辅助只做"锚点落在 bridge 后白片边界外 >2px 时，整结点平移到最近边界像素并归零自身与相邻手柄"，不删除结点、不插角、不细分。

## F-03 `pseudocode-not-executable`（P1）— fixed

**接受。撤销原伪代码，改为已在本机执行的 Python。**

- 攻击者 B2 的三处错误（列表加整数、float 索引 DT、8 元素结点）属实；`curve_fit.py:467` 结点固定 6 个 float。
- 可执行形式（本轮脚本已运行）：`p = np.rint(np.asarray(node[:2], float)) + PAD`；`k = int(labels[y, x])`；`shift = np.array([xs[k-1]-x, ys[k-1]-y], float)`；`node[:2] += shift`；`node[2:4] = node[:2]`；`node[4:6] = node[:2]`。相邻结点只改 `prev[4:6]=prev[:2]`、`next[2:4]=next[:2]`。
- 新增单测 `test_snap_keeps_six_float_nodes`：断言所有结点 `len==6` 且 `np.all(np.isfinite(node))`。

## F-04 `dedupe-handle-flip`（P1）— fixed

**接受，删除整个 dedupe 步骤。**

- 攻击者 B3 的 A/B/C 场景证明"删中间点 + 只归零前者 leaving"会让 A→C 曲线鼓出 8.873px。本方案不再删除任何结点，因此不存在手柄继承问题。
- snap 只平移锚点并**同时归零该结点两个手柄及其相邻结点朝向它的手柄**，把受影响跨度变成零手柄弦；本轮实测前片 max 6.0→2.0、>3px 12→0（`proposer-v3-snap-probe`）。
- 固化回归测试 `test_dedupe_handle_flip_does_not_reappear`：构造 A(0,0)/B(10,0)/C(20,0)、B.outgoing=(18,-20) 的等价输入，断言不删除结点且曲线采样 max|y|≤2。

## F-05 `projection-cross-boundary-component`（P1）— fixed

**接受，目标边界改为 bridge 后 alpha 的 RETR_EXTERNAL 轮廓。**

- 攻击者 B5 显示 RETR_CCOMP 会把窄带锚点投向孔壁（shift 仅 2px，绕不过 proj_max=15）；`critic-v2-residual` 显示左袖 4/5、后片 6/6 个残余锚点靠近被桥接缺口。
- 修正：目标边界 `B` 由 `_bridge_small_edge_notches(alpha)` 的 `cv2.findContours(..., RETR_EXTERNAL, ...)` 生成（`output/proposer-v3-snap-probe-2026-11-30.py:20-30` 已以此实现），因此桥接过的缺口壁不再是候选目标，不会把桥接重新拉回。内孔路径不参与 snap。
- 这是改用最小 snap 而非完整投影的直接收益；不再需要 `proj_max` 这类无法可靠拦截的阈值。

## F-06 `corner-insert-after-dedupe`（P2）— fixed

**接受，取消插角步骤，并固定真角真值来源。**

- 既然不删点也不插角，就不存在"插入后 1px 相邻段"；锚点数保持 `mask_paths(alpha,1.)` 的 83/50/70/4（`proposer-v3-snap-probe`）。
- `corner coverage` 改用**独立真值**：对 bridge 后 alpha 外轮廓跑 `cv2.approxPolyDP(..., epsilon=2.0, True)` 得到真角列表，断言每个真角 3px 内有锚点；不再用 `_sharp_corners` 既当真值又当被评判对象（攻击者指出它对 10x10 方形只找到 2 角、贴布只找到 2 角）。epsilon=2.0 固定写入测试常量。

## F-07 `accepted-risk-requires-human-signature`（P1）— fixed

**接受，撤销 `superseded_by_user_decision` 写法。**

- 该 status 不在 schema 枚举（`contracts/review-findings.schema.json:26,31-33`；`scripts/adversarial-review.mjs:8,45-49`），实跑 exit=2；用户裁决 `output/user-decision-2026-11-30.md:12` 明确"裁决不等于 F-01 已 fixed"，且未点名 stroke-outset 两条 finding。
- 修正后的合规写法：`reviews/2026-11-30-stroke-outset/critic.json:12,24` 两条保持 `open`，本会话不动。若人工确需关闭，须由人工在新 critic.json 中写 `status=accepted_risk` 并填 `approvedBy`、`approvalEvidence`（指向 `output/user-decision-2026-11-30.md:5-12` 原文及具体风险）、`mitigation`、`rollbackPlan`，否则门禁 exit=2（`AGENTS.md:32`、`SKILL.md:60`）。
- 本新评审按 F-07 如实报告该治理缺口；在人工签字或 Critic 复核前，不得宣称历史评审已关闭，也不得据此进入实现阶段。

## F-08 `report-md-generated-not-editable`（P2）— fixed

**接受。裁决注记只能编码为 finding，不能写 report.md。**

- `scripts/adversarial-review.mjs:98-130` 每次运行覆盖生成 `report.md`，无自由文本入口。
- 修正：F-07 的处置写入本评审的 finding `claim/evidence`（本文件 F-07 段即审计载体），不依赖手工编辑任何 `report.md`，不改门禁脚本。

## F-09 `test-dense-pen-coverage-dropped`（P1）— fixed

**接受，恢复曲线级断言与帧边断言。**

- 改写规格修正为：`test_front_v_is_sparse_and_pen_hugs_white_alpha_edge` **保留** `_dense_pen_points`（`test_psd_contour_regression.py:98-108`）与 `:213-216` 的四边裁剪断言；把 `:220-227` 的阈值改为新目标：密集钢笔采样到 **bridge 后白片 alpha** 的 DT `p95≤2px`，并删除"白片距离显著大于外沿距离"的旧目标断言；`:229-232` 锚点 DT 作为**补充**而非替代。
- 增加 F-04 的手柄翻转用例（见 F-04），确保锚点达标而曲线鼓出不能通过。
- 帧边断言保留的理由：攻击者发现后片 6 个锚点在 y=0/x=0；本轮左袖残余 4.0px 样本也在帧顶（第 0 节），必须守住。

## F-10 `subdivision-small-shape-contract`（P2）— fixed

**接受，撤销贴布 ≥8 锚点硬门槛。**

- 攻击者 B6：10x10 方形 4 锚点、chord=9px 无 >80px 跨度可插；贴布插到 8 点后 chord 仍 362px，`max_span=80` 既不是触发条件也不是最终保证。
- 修正：不再因锚点数少而细分。贴布实测 4 锚点即矩形四角、`path_boundary_error=0`、无游离点（`critic-notes.md:49`），按"简单矩形保持 4 点"处理。细分只在**明确需要**（真角间存在弯曲且 chord>max_span）时按曲率触发，并循环到最大 chord≤max_span 或达到迭代上限；对纯矩形不触发。该条从验收表移除，改为 `test_simple_rectangle_keeps_four_anchors` 断言保持 4 点。

## F-11 `root-cause-scope`（P2）— fixed

**接受，收窄归因表述。**

- 改为：`align_outer_ink=True` **且** `outer_offset<=0` 的组合触发 `curve_fit.py:638` 的 `_outer_pixel_edges` 与 `:642` 的 `refine_err=.25`，才产生 463/357/294；攻击者复现的 `align_true_off11_1111` 为 87/4/106/211，不暴涨但到白片中位 10.46–11.0、>3px 全数，证明"只关 align_outer_ink 而保留外推"仍脱离白片。因此必须同时停用 `outer_offset`，不能二选一。

## F-12 `gate-command-infeasible`（P2）— fixed

**接受，修正验证命令。**

- 本轮已生成符合门禁 schema 的 `reviews/2026-11-30-blue-anchor-detach-v2/proposer.json`（含 reviewId/role/identity/findings，每条含 REQUIRED 字段），`output/proposer-blue-anchors-v2-2026-11-30.json` 仅是提案初稿，不再作为 `--proposer` 输入。
- 命令改为 `node scripts/adversarial-review.mjs --critic reviews/2026-11-30-blue-anchor-detach-v2/critic.json --proposer reviews/2026-11-30-blue-anchor-detach-v2/proposer.json --out output/proposer-v2-gate.md`；若无需回应可只用 `--critic`。

---

## 收敛后方案摘要（供 Critic 复核）

1. `psd_import.py:190,199`：`mask_paths(alpha_crop, 1.)`，不再传 `outer_offset`；随后调用 `snap_outlying_anchors`（唯一调用点）。
2. `curve_fit.py`：新增 1 个 snap 函数；**不新增** dedupe / 插角 / Canny / 细分函数。
3. 验收：曲线级、bridge 后白片 alpha 的 DT；前片 p95≤2 且 >3px=0（本轮实测满足），左袖仍有 1 个 4.0px 帧顶样本**如实登记未达标**，后片 p95≤2（实测满足），贴布保持 4 锚点。
4. 旧评审两条 P1 保持 open；关闭需人类 `accepted_risk` 四字段签字。
5. 所有 fixed 项需攻击者复核；P-09 不标完成。

| ID | 状态 | 收敛点 |
|---|---|---|
| F-01 | fixed | 承认默认口径不达标；口径改为 bridge 后白片、曲线级；左袖 4.0px 如实登记 |
| F-02 | fixed | 撤销无调用点函数，唯一调用点写死在 psd_import.py:190/199 |
| F-03 | fixed | 伪代码换成已执行脚本，结点恒 6 float |
| F-04 | fixed | 取消 dedupe，手柄同步归零，8.873px 场景固化为测试 |
| F-05 | fixed | RETR_EXTERNAL + bridged 边界，不投孔壁、不拉回桥接缺口 |
| F-06 | fixed | 不插角；真角真值改用 approxPolyDP eps=2.0 |
| F-07 | fixed | 撤销非法 status；旧两条保持 open；关闭需人工签字四字段 |
| F-08 | fixed | 注记编码为 finding，不写 report.md |
| F-09 | fixed | 保留密集钢笔曲线 DT 与帧边裁剪断言，锚点 DT 仅补充 |
| F-10 | fixed | 撤销 ≥8 硬门槛，简单矩形保持 4 点 |
| F-11 | fixed | 根因收窄为 align_outer_ink=True 且 outer_offset<=0 组合 |
| F-12 | fixed | 门禁命令指向本轮符合 schema 的 proposer.json |

本会话不定级、不自行放行。

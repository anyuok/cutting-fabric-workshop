# 第 2 轮独立攻击者（Critic）复核笔记 — P-09 第六轮「拐角加点」

- 复核日期：2026-12-01
- identity：`critic-corner-anchors-2026-12-01`（与第 1 轮同一 identity）
- 复核范围：仅第 1 轮 `critic.json` 的 8 条 `status:open` findings（001–008）。**未开新战场**，未新增任何 finding；未发现需要按「第 1 轮全量扫描漏掉」另行说明的新 P0/P1。
- 判定口径：`fixed` / `rejected` / `false_positive` / `accepted_risk` / 保持 `open`。本轮无人工书面签字，故**未使用 `accepted_risk`**。7 条判 `fixed`（均写 `verifiedBy`），1 条（004）保持 `open`。

---

## 1. 上下文隔离声明

### 实际读取（白名单内）
- `reviews/2026-12-01-corner-anchors/critic.json`（第 1 轮 findings）
- `reviews/2026-12-01-corner-anchors/*.json`：`measure-baseline-2026-12-01.json`、`regression-baseline-2026-12-01.json`、`measure.json`、`regression.json`、`bidirectional.json`
- `reviews/2026-12-01-corner-anchors/validate-*.py`（4 个：production / regression / bidirectional / mutants）
- `output/_critic_*.py`：`_critic_geom2.py`、`_critic_geom5.py`（第 1 轮自有探针，读源码并重跑）
- `src/plugin-service/app/curve_fit.py`、`src/plugin-service/app/psd_import.py`、`src/plugin-service/tests/test_psd_contour_regression.py`
- `AGENTS.md`、`agent/rules/task-board.md`、`spec/生产文件验收标准-2026-12-01.md`、`docs/07-计划/插件实现任务板-v0.1.md`
- `git status --short`、`git diff --stat`、`git diff -- "docs/07-计划/插件实现任务板-v0.1.md"`

### 明确未读取（禁止项，遵守）
- `reviews/2026-12-01-corner-anchors/change.md`
- `reviews/2026-12-01-corner-anchors/proposer.json`
- `reviews/2026-12-01-corner-anchors/critic-notes.md`（虽疑似第 1 轮自有笔记，但属 `.md` 非白名单 `*.json`/`validate-*.py`，为稳妥不读）
- `report.md`、任何 judge / final-review / 提议者自述自评文字
- `docs/02-设计/线条流畅度问题与两步方案-2026-11-30.md`（虽在 `critic.json.target.evidenceUsed` 列出，本轮未取用，不影响复核）

> 结论：所有判定只认本轮亲自跑出的命令输出、亲自读到的源码行号、亲自写的一次性内联脚本结果；未采信任何「已修复」声明。任务板 `docs/07-计划/插件实现任务板-v0.1.md` 属白名单，仅用于核对 008 的代码留痕事实与 Q14/Q18/Q19 登记状态，不用其叙事替代自跑证据。

### 写操作范围（仅 2 个文件）
- 覆写 `reviews/2026-12-01-corner-anchors/critic.json`（保留全部第 1 轮字段，逐条增 `status` / `round2Evidence` / `verifiedBy`）
- 新建 `reviews/2026-12-01-corner-anchors/critic-round2-notes.md`（本文件）
- 未改任何源码 / 测试 / 证据脚本 / JSON 证据；未 `git add` / `commit`；未改 `proposer.json` / `change.md` / 任务板。
- 注：`validate-corner-bidirectional-2026-12-01.py` 为任务**指定必跑命令**，其自身会重写 `bidirectional.json`；本人重跑后 stdout 与重跑前文件内容逐字一致（XS/2XL/a9a4 数值相同），非本人手改证据。

---

## 2. 逐维度验证清单

| 维度 | 本轮实际做的验证 | 结论 |
|---|---|---|
| 正确性 | 合成角 `path_outward_error`、(c) `max_outward` 阈值对比、(a) 0.688px、(b) 左袖同进程 before/after、双向三样张 `pen_out_max`、mutant no-op/guard-off/outward-relaxed/dedupe | 001/002/003/004(a) 均有自跑数值支撑；004(b) 结构性风险仍在 |
| 数据与租户 | 本轮为纯几何算法（`reinforce_corner_anchors`），不新增数据源、不跨租户、不读写 ERP/外部服务；`read_regions` 两处生产调用点 `psd_import.py:419/:434` 均在 `_prune_redundant_anchors` 之后、`_scale_paths` 之前，传 `opaque=alpha>127` 布尔切片（`:398/:411/:431`）；`git status` 显示 `manifest.yaml`/`contracts/` 无改动 | 无租户/数据面缺陷；005 的 white 口径已与 `mask_paths` 对齐 |
| 并发 | 目标函数为无共享状态的纯函数（局部 `result` / `nodes`）；monkeypatch 证据脚本在进程内单点改 `pi.reinforce_corner_anchors` 且末尾恢复 `original`（`validate-corner-bidirectional-2026-12-01.py:90`、`validate-corner-regression-2026-12-01.py:200`）；本人内联脚本亦在末尾恢复 | 无并发/全局状态竞争；未新开战场 |
| 契约 | `curve_fit.py:878-884` docstring 明确 white 口径、max_inserts per path、~1.5px 容差；`:886-887` 统一 `unchanged()` 返回；`boundary_target` 欧氏复核 `:922-935`；无新增页面/接口/权限/能力/回写字段；`spec:7/:90` Q12 公差未定 | 005/006/007 契约一致性修复；Q12 未擅自当完成线 |
| 安全 | 无外部调用、无凭证、无注入面；`_sample_outside`（`curve_fit.py:48-59`）对越界返回 1e9 且坐标 clip；补点锚点均在白片边界带内，`anchor_out_gt_0_5=0` | 无安全缺陷 |
| 兼容性 | 20 项轮廓回归单测 `Ran 20 tests OK`（56.7s）；`test_pattern_notches.py` 19 项 + `test_auto_psd.py` 10 项 `OK`；`git diff --stat` 显示算法为新增函数，未改既有导出字段结构；既有 `read_regions` 返回结构不变 | 向后兼容，未破坏既有测试 |
| 可测试性 | `validate-corner-mutants` 7 组 mutant（含本人内联自建 no-op/guard-off）证明 4 用例非空、hole 守卫真实覆盖、向外鼓/按弦去重/净改善/深口袋守卫均有护栏；`CornerReinforcementTests` 由 3 → 4 用例并含正负双向断言与 mutant sanity | 002 空测试根因消除 |

---

## 3. 必跑命令与输出要点（本人亲自执行）

1. `PYTHONPATH=. ./.venv/Scripts/python.exe tests/test_psd_contour_regression.py -v`
   → `Ran 20 tests ... OK`（含 `CornerReinforcementTests` 4 项全部 `ok`）。
2. `for f in test_pattern_notches.py test_auto_psd.py; do ... -q; done`
   → `Ran 19 tests OK` / `Ran 10 tests OK`（合计 29 项；任务口径「50 项相关单测」实际为 20+29=49 项，与第 1 轮量级一致）。
3. `validate-corner-bidirectional-2026-12-01.py`（重写 `bidirectional.json`）
   → before/after 三样张 `pen_out_max`：XS `2.01→2.01`、2XL `10.56→10.56`、a9a4 `1.44→1.44`（**三份零增长**）；`pen_out_gt_1`：XS `297→316`(+19)、2XL `297→298`(+1)、a9a4 `326→326`(+0)；`anchors`：XS `459→481`、2XL `747→756`、a9a4 `553→553`；`corners_gt_3`：XS `26→0`、2XL `2→0`；`anchor_out_gt_0_5=0`、`duplicates=0`、`stair_edges=0` 全保持。
4. `validate-corner-mutants-2026-12-01.py`
   → `REAL failures: []`；`no-op` → 4 用例**全失败**；`guard_off` → `test_hole_loop_is_not_reinforced` 失败；`outward_relaxed(max_outward 1→2)` → 3 用例失败；`dedupe_by_chord` → 2 用例失败；`maxpeak_off` / `no_net_improvement` → `test_hole_loop_is_not_reinforced` 失败。无 mutant 全绿。
5. `output/_critic_geom2.py`（第 1 轮 G1/G2/G5 探针，跑在重写版上）
   → G2 `path_outward_error(cut)=0.000 / fixed=0.688`，`max sampled outward fixed=0.750`（第 1 轮为 1.612/1.625）；G5 `alpha_128:4→6`、`alpha_1:4→4`（第 1 轮为 4→5，半透明不再误判实心）、`bool:4→6`。G6 段因 `inspect.getsource` 对 importlib 动态类抛 `TypeError` 中断（探针自身缺陷，非实现缺陷；且不影响已跑完的 G1/G2/G5，本人另以直接读源码替代校验）。
6. `output/_critic_geom5.py`（第 1 轮 J1/J3 探针）
   → J1 `final inserts=15`（第 1 轮 `+0`，多角漏插已消除）；J3 仍印 `r=40` 两角 30px 覆盖 `x=10..120`（探针内硬编码 40，非当前 28，故本人另以 28 复算，见下）。

### 本人一次性内联脚本（`python - <<'PY'`，未落盘）
- **(a)** 合成 cut-corner fixture（`CornerReinforcementTests._cut_fixture()`）：最终实现 `cut=0.000 → fixed=0.688`，`len 4→6`；`_max_outward fixed=0.750`（测试阈值 `<=1.0`）。
- **(b)** 同进程 monkeypatch + `vp.piece_info/corner_metrics/inverse`：左袖-XS `before == after == {anchors:51, corners_gt_1_5:5, max_corner_peak:2.24, mean_corner_peak:1.45}` → **量测伪影成立**（`measure.json` 仍报 1→5 是 `before_chain` 模拟链路 443 锚点 vs 真实 459/481 反推的口径不对称）。
- **(c)** `max_outward=1.0` → `path_outward_error=0.688` / `_max_outward=0.750` / `len 6`；`max_outward=2.0` → `1.612` / `1.625` / `len 5`（**精确复现第 1 轮回归值**），阈值确为修复关键。
- **001 归一化**（自写 `pen_out_counts` 复刻 `measure()` 24 点采样）：XS `before anchors=459 gt1=297 pen_out_max=2.01 占比2.6961%`；`after anchors=481 gt1=316 pen_out_max=2.01 占比2.7374%`；`pen_out_max` 不变、占比基本持平 → +19 为采样密度效应而非方向性劣化。
- **002**（自建 no-op / guard_off mutant）：no-op → 4 用例全失败；guard_off → `test_hole_loop_is_not_reinforced` 失败。
- **003**（一条长弦 4 真角）：默认 `+15` 插入、`path_outward_error=0.969<=1.0`；`test_multiple_corners_on_one_shared_chord` 存在。
- **005**：`alpha_1 → 4→4`、`alpha_128 → 4→6`、`bool → 4→6`。
- **006**：all-empty 早退 `returned is input? False`、值 equal；`10.123456789 → 10.12346`；hole 分支 `4→4` 且值 equal。
- **007**：按 `curve_fit.py:902-911` 精确重建 band/DT → `band px=280 labels.max=280 自映射0错`；`checked=3504` 中 label 非欧氏最近 `125`（`max_extra=1.062px`），经代码 7×7 复核降至 `104`（残差在已披露 ~1.5px 容差内）。
- **004(b)**：`corner_radius=28` 两角相距 30px → y=50 覆盖 `x=22..108`（87px）；`radius=40` → `10..120`（111px）。28 仅缩小、未消除连片。

---

## 4. 逐条 finding 复核命令与结论

| ID | 级别 | verdict | 关键命令/证据 | 结论要点 |
|---|---|---|---|---|
| 001 | P1 | **fixed** | 命令 1/3/4；内联 (a)(c)+归一化；`test_psd_contour_regression.py:699-706`；任务板:13/:64；`spec:7/:90` | (i) 三样张 `pen_out_max` 零增长自跑确认；(ii) mutant `outward_relaxed` 与内联 `max_outward=2.0` 精确复现 1.612，三重双向断言有效；(iii) +19/+1 如实登记、非方向性劣化（占比持平、`pen_out_max` 不变）；(iv) 0.688px 栅格残差自跑确认、Q19「不得写成零偏差或已达标」、Q12 仍 open、P-09 仍待验证。四条件成立 → closed |
| 002 | P2 | **fixed** | 命令 1/4；内联 002；`test_psd_contour_regression.py:717-721/:723-735/:744-747` | 4 用例不再空（no-op 全失败）、hole 守卫被真实外向孔环 + `_guard_off` mutant 覆盖 |
| 003 | P2 | **fixed** | 命令 1/4/6；内联 003；`curve_fit.py:992-994/:1002-1004`；`test_psd_contour_regression.py:749-765` | 同一长弦多角由 +0 → +15；按弦上参数 t 去重；有专门回归测试且 `dedupe_by_chord` mutant 会触发失败 |
| 004 | P2 | **open** | 命令 3；内联 (b)/004(b)；`bidirectional.json:82-89/:431-437`；`measure.json:148-164`；`curve_fit.py:902-905`；任务板:59/:63/:64 | (a) 左袖「1→5 恶化」确为口径不对称伪影（同进程 before==after）；(b) 圆邻域连片覆盖设计性桥接的结构性风险仍在（28 仍连片、无 bridge/notch 判据），已按 Q19→Q14/Q18 登记 `open` 待裁决、未擅自关闭 → 保持 open（P2 不阻断门禁） |
| 005 | P3 | **fixed** | 内联 005；命令 5 G5；`curve_fit.py:890-893/:878-881`；`psd_import.py:398/411/431` | bool 原样 / 0-255 按 >127，与 `mask_paths`/`snap` 对齐；1..127 半透明不再误判；docstring 表述修正 |
| 006 | P3 | **fixed** | 内联 006；`curve_fit.py:886-887/:895/:898/:901/:911/:953/:1039` | 全部分支统一 `unchanged()`（一致副本 + round(5)），无别名泄漏、无未舍入分支 |
| 007 | P3 | **fixed** | 内联 007（精确重建）；`curve_fit.py:922-935/:884`；`test_psd_contour_regression.py:707` | 邻域欧氏复核已加 + docstring 明示 ~1.5px 容差（suggestion 两方案均落实）；残差 1.062px 在披露容差内，按 P3 精度隐患口径 closed；残差如实登记 |
| 008 | P3 | **fixed** | `git diff -- "docs/07-计划/插件实现任务板-v0.1.md"`；`grep`；`git status --short` | 任务板:13 第六轮完整记录、:31 P-09 变更记录追加、:64 Q19 登记常量+0.688px+Q12/Q14/Q18 待裁决；`manifest.yaml`/`contracts/` 无改动；P-09 仍待验证。第 1 轮「零命中」已不成立 |

---

## 5. 未关闭项清单

1. **CRITIC-CORNER-004（P2，唯一未关闭 finding）**：圆邻域（`corner_radius=28` 实心圆并集）在相邻角较近时仍连片覆盖直边/设计性桥接，代码无「是否设计性桥接」判据，仅靠 `min_peak/max_peak/max_outward` 阈值过滤（`curve_fit.py:902-905/:969/:1023`）。已按任务板 Q19→Q14/Q18 登记为 `open` 待业务样例裁决，**未擅自关闭**。按 AGENTS.md:32「未关闭的 P0/P1 阻断」，P2 不阻断门禁。
   - 建议（沿用第 1 轮 suggestion，不新增 finding）：候选区改角点局部弧长窗口 + bridge/notch 保护掩码，或 Q14/Q18 样例裁决前关闭该区域插入，并补 left-sleeve 型样例回归测试。

2. **非 finding 但如实登记的业务待裁决（不计入门禁阻断）**：
   - 任务板 Q9（P-09 需用户在 Photoshop 看图确认，`open`）、Q12（度量/样本/公差/责任人未定，`open`）、Q14 / Q18（缺口与孔样例未分，`open`）、Q19（算法常量与 0.688px 栅格残差由实现单方面决定，`open`）。
   - `pen_out_gt_1` XS +19 / 2XL +1：未消除，已如实登记为采样密度效应并留在 Q19/Q12 待裁决语境，未宣称达标。
   - 合成角 0.688px 栅格级向外残差与 ~1.5px 欧氏容差：已披露、由单测 `<=1.0` 锁定为实现护栏，未写成零偏差或达标。
   - 全量 51 文件回归 / 8765 服务重启：本轮不在必跑命令与白名单内，**未自跑、未采信任何自述**，不作达标依据。

---

## 6. 门禁预期（就本 Critic 复核范围）

- 未关闭的 **P0 / P1：0 条**（唯一 P1 的 001 已由本 identity 复核 `fixed`）。
- 未关闭的 P2：1 条（004），按规则不阻断。
- 预期门禁：**PASS**（前提：裁决者侧 `report.md` 的 P0/P1 口径与本复核一致；本轮受隔离禁止读取 judge/report/final-review 文件，不对其内容作断言）。
- 仍存在的真实风险：004(b) 的圆邻域连片覆盖设计性桥接（结构性、待 Q14/Q18 样例裁决）；以及 0.688px 栅格残差 / +19 采样计数增长这类**已登记但未消除**的实现护栏级残差，需在 Q12 公差裁决后复核，不能当 P-09 完成线。

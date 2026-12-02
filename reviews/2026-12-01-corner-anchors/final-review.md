# 独立裁决书 · P-09 第六轮「拐角加点」

- 裁决者 identity：`judge-corner-anchors-2026-12-01`
- 评审对象：`review-corner-anchors-2026-12-01`（diff + 8 条 findings + 证据结果 + 门禁输出）
- 角色边界：本裁决者只判定「评审流程是否合规闭合、门禁结论是否成立、本轮代码变更能否标为通过独立对抗性评审」；不重做全量扫描、不复核实现细节正确性、不引入新事实、不替攻击者补分析、不开新战场。全部输入只读；唯一写入文件为 `reviews/2026-12-01-corner-anchors/final-review.md`；未修改任何源码 / 测试 / 证据 JSON / `critic.json` / `proposer.json` / `change.md` / 任务板 / `report.md`；未 `git add`、未 `commit`。
- 只读核对清单：`critic.json`、`proposer.json`、`report.md`、`critic-round2-notes.md`、`change.md`（仅作背景）、`bidirectional.json`、`regression.json`、`measure.json`、`measure-baseline-2026-12-01.json`、`regression-baseline-2026-12-01.json`、`validate-corner-bidirectional-2026-12-01.py`、`scripts/adversarial-review.mjs`、`docs/07-计划/插件实现任务板-v0.1.md`、`AGENTS.md`、`agent/rules/task-board.md`、`agent/rules/git-workflow.md`、`spec/生产文件验收标准-2026-12-01.md`，以及 `git status --short`、`git diff --stat`。

---

## 裁决结论

**通过**。

一句话理由：门禁按 `scripts/adversarial-review.mjs` 规则只读复算确为 PASS（唯一 P1「CRITIC-CORNER-001」已 `fixed` 且 `verifiedBy` 等于攻击者自身 identity、无未关闭 P0/P1、未使用 `accepted_risk`），三方 identity 互异且攻击者声明上下文隔离，8 条 findings 逐条回应闭合，证据链与任务板留痕齐备，「本轮评审通过」与「P-09 完成」未被混淆，评审流程合规闭合。

**6 条判定清单：全过。无阻断项，不判返工。**

---

## 判定清单逐条结论

### 1. 门禁合规 —— 通过

- 规则本身（`scripts/adversarial-review.mjs`）：`BLOCKING = new Set(['P0','P1'])`；`pendingReview = findings.filter(item => item.status === 'fixed' && item.verifiedBy !== critic.identity)`；`blocking = findings.filter(item => BLOCKING.has(item.severity) && (item.status === 'open' || pendingReview.includes(item)))`；`verdict = blocking.length ? 'BLOCK' : 'PASS'`；`process.exit(blocking.length ? 1 : 0)`。
- 只读复算命令（`node -e` 按上述规则跑 `critic.json`）：`critic.identity = critic-corner-anchors-2026-12-01`；`findings` 8 条中 7 条 `status=fixed` 的 `verifiedBy` 均为 `critic-corner-anchors-2026-12-01`，1 条（004）`status=open` 且无 `verifiedBy`；`pendingReview = []`；`blocking = []`；`VERDICT = PASS(exit0)`。`report.md` 的「结论：**PASS**（无未关闭的 P0/P1）」「统计：P0 0 · P1 1 · P2 3 · P3 4」「## 阻塞项：无。」与复算及 `critic.json` 级别分布（P0=0 / P1=1 / P2=3 / P3=4）三者一致，退出码 0 成立。
- **P1 CRITIC-CORNER-001**：`status=fixed`、`verifiedBy = "critic-corner-anchors-2026-12-01"`（`critic.json` findings[0]），与 `critic.identity` 相同 → 不落入 `pendingReview`，故不阻断；`report.md` 该行标注「fixed（已复核）」。核心指标零增长见第 4 条。
- **未关闭的 P0/P1：无**。P0 为 0 条；唯一 P1（001）已 `fixed` 且经攻击者复核；唯一 `open` 的 `CRITIC-CORNER-004` 为 P2，`BLOCKING` 不含 P2，按规则不阻断（`critic.json` 004 `round2Evidence` 与 `critic-round2-notes.md`「6. 门禁预期」同口径）。
- **`accepted_risk`：未被使用**（`critic.json` 中 0 条，复算结果为 0）。因此 `scripts/adversarial-review.mjs` 对 `accepted_risk` 要求的 `approvedBy` / `approvalEvidence` / `mitigation` / `rollbackPlan` 四个人工签字字段不触发、无需提供；`critic-round2-notes.md` 开头亦明确「本轮无人工书面签字，故**未使用 `accepted_risk`**」，与 `AGENTS.md` 硬性规则「`accepted_risk` 需人工书面确认」相容。

### 2. 三方角色隔离 —— 通过

- 三个 identity 互不相同：`proposer.json` 的 `identity = proposer-corner-anchors-2026-12-01`、`critic.json` 的 `identity = critic-corner-anchors-2026-12-01`、本裁决者 `judge-corner-anchors-2026-12-01`；门禁脚本「critic 与 proposer identity 不得相同」校验通过（复算 `critic===proposer ? false`），满足 `AGENTS.md` 硬性规则「提议者、攻击者、裁决者不得由同一会话兼任」。
- 攻击者上下文隔离已声明：`critic.json` 的 `target.excluded` 明列 `change.md`、`proposer.json`、「所有提议者自述/自评文件」、`report.md`、`scripts/adversarial-review.mjs`；`critic-round2-notes.md`「1. 上下文隔离声明」列出白名单读取项与「明确未读取（禁止项）」，含 `change.md`、`proposer.json`、`critic-notes.md`、`report.md`、「任何 judge / final-review / 提议者自述自评文字」，并写明「所有判定只认本轮亲自跑出的命令输出……未采信任何『已修复』声明」；笔记「6. 门禁预期」同时声明本轮受隔离不读 judge / report / final-review、不对其内容作断言。

### 3. 回应完整性 —— 通过

- `critic.json` 的 8 条 findings（CRITIC-CORNER-001~008）与 `proposer.json` 的 8 条 `responses` 逐条 id 对齐：只读复算 `all findings have response? true`、`no stray response? true`；`report.md`「全部条目」表每行「回应」列均有内容。
- 对保持 `open` 的 `CRITIC-CORNER-004`：`proposer.responses` 对应该条的 `response` 明确「建议拆成两部分由攻击者复核，提议者不单方面关闭」，给出 (a) 证伪与 (b) 结构性风险仍成立的理由，并写明「属 Q14/Q18 未裁决业务样例……本轮不单方面用算法裁掉业务未决问题，已登记任务板待确认区」「若攻击者判定 (b) 必须在本轮闭环，提议者接受返工并按 Q14/Q18 停手」；`critic.json` 004 保持 `status=open`，`round2Evidence` 写明「按逐条要求 (b) 未闭环，保持 open（P2，不阻断门禁）」。
- 已登记到待确认区：任务板「待确认问题」Q19 行（`status=open`）明载「圆邻域连片覆盖设计性桥接对应 Q14/Q18 样例」，`critic.json` 004 `round2Evidence` 与 `critic-round2-notes.md`「5. 未关闭项清单」第 1 条均指向该登记。

### 4. 证据链 —— 通过

- **同进程同口径**：`validate-corner-bidirectional-2026-12-01.py` 头部注释说明「reinforcement function monkeypatched to a no-op for BEFORE. Both states are mapped back to the layer alpha crop with the same scale/offset inverse, so the comparison has no round-trip asymmetry」；脚本内 `original = pi.reinforce_corner_anchors`、`for tag, disabled in (('before', True), ('after', False))`、no-op 与 `original` 单点切换、末尾恢复 `original`；`bidirectional.json` 顶层 `before` / `after` 两份各含同三份样张、同字段结构（`corners` / `smooth` / `pieces`）。`change.md` 与 `proposer.json.target.verification` 均以此为新权威口径。
- **P1 核心指标在证据里**：只读抽取 `bidirectional.json` 的 `before|after.<样张>.smooth.pen_out_max` = XS `2.01→2.01`、2XL `10.56→10.56`、a9a4 `1.44→1.44`（三份零增长，均标记 ZERO-GROWTH）；`pen_out_gt_1` XS `297→316`(+19)、2XL `297→298`(+1)、a9a4 `326→326`；`corners_gt_3` XS `26→0`、2XL `2→0`；`anchor_out_gt_0_5` / `duplicates` / `stair_edges` 前后均为 0。与 `critic.json` 001 `round2Evidence`、`critic-round2-notes.md`「3. 必跑命令」第 3 条、`change.md` 改后证据表一致。`bidirectional.json` 的 `before|after[XS].pieces["左袖-XS"]` 逐字段完全相同（`{anchors:51, corners_gt_1_5:5, max_corner_peak:2.24, mean_corner_peak:1.45}`，`identical? true`），与 004(a) 量测伪影结论一致。
- **change.md 如实记录三项证据缺陷/残差**：`pen_out_gt_1` 的 `+19/+1`（「改后证据」段与「已知限制」段）、`0.688px` 栅格级向外残差（多处，并注明「不是零偏差」）、`measure.json` 口径不对称（「本轮新增权威口径……消除口径不对称」与「004 左袖-XS『恶化』是量测伪影：原 `measure.json` 的 `before` 是模拟链路……`after` 是真实导出再反推……口径不对称」）。`critic.json` 001 `round2Evidence` (iii)(iv) 亦记录 +19/+1、0.688px 残差及 before anchors 443/459 的口径不对称。
- **第一轮证据归档为 baseline，未被悄悄覆盖**：`measure-baseline-2026-12-01.json`、`regression-baseline-2026-12-01.json` 均存在；`diff -q` 显示二者与当前 `measure.json` / `regression.json` 均「DIFFERENT」；`regression-baseline-2026-12-01.json` 的 `after` XS 仍保留第一轮 `pen_out_max=3.31` / `pen_out_gt_1=338` / `anchors=473`，而当前 `regression.json` 的 `after` XS 为 `2.01` / `316` / `481`（改后）。即第一轮回归数值可在 baseline 中查到、当前文件为改后数值，符合 `change.md`「其原始快照归档为 `*-baseline-2026-12-01.json`」与 `proposer.json.target.verification` 的自述。

### 5. 任务板留痕 —— 通过

- 第六轮已登记：`docs/07-计划/插件实现任务板-v0.1.md`「当前执行」有完整「2026-12-01 第六轮（用户反馈『很多拐角还是出现问题，考虑角那里增加点』）」段（技术依据：两阶段 `reinforce_corner_anchors` 与各阈值；双向权威证据 `bidirectional.json`；`corners_gt_3 26→0`、`pen_out_max` 三份零增长、`pen_out_gt_1 +19/+1` 归因、0.688px、49 项单测与 mutant 结论、Q19 待裁决）；P-09 任务表行的「证据」列与「变更记录」列均追加第六轮条目。符合 `AGENTS.md` 硬性规则「没有证据不算完成：任务板必须写技术依据与验证证据」及 `agent/rules/task-board.md`「每个任务必须写」的「技术依据 / 证据 / 变更记录」三列要求。
- P-09 状态仍为「待验证」：任务表 P-09 行状态列 = `待验证`；文件抬头「没有证据只能标『待验证』」。
- Q19 已登记：待确认区 Q19 行 `status=open`，含 `max_outward=1.0` / `min_peak=1.5` / `max_peak=8` / `corner_radius=28` 与 0.688px 残差，写明「目前均由实现单方面决定……在此之前一律为实现护栏、不得写成零偏差或已达标」，指向 Q12 / Q14 / Q18。
- Q9 / Q12 / Q14 / Q18 仍为 `open`：待确认区四行状态列均为 `open`（Q9 阻塞 P-09；Q12、Q14、Q18 阻塞任务为「无」），与 `spec/生产文件验收标准-2026-12-01.md`「6. 待确认」表一致。

### 6. 完成边界 —— 通过（明确区分两件事）

- **本轮代码变更可标「通过独立对抗性评审」**：`report.md` 为 PASS 且无未关闭 P0/P1，满足 `AGENTS.md` 硬性规则「关键实现方案与代码变更，在采纳或完成前必须通过独立对抗性评审；未关闭的 P0/P1 阻断合并与任务完成」与 `agent/rules/task-board.md`「完成判定」中「技术/实现任务的 `reviews/<date>-<topic>/report.md` 对抗性评审结论为 PASS，且无未关闭 P0/P1」这一条；且三方隔离、逐条回应、证据链、任务板留痕均闭合。
- **P-09 整体仍只能停在「待验证」**：`spec/生产文件验收标准-2026-12-01.md:7` 明载「度量方法、样本、公差和责任人未齐之前，本文不能当作 P-09 的完成线，也不能把『精准』写成零偏差」；`:90` 的 Q12（度量方法、样本、公差、责任人）未定；Q9（任务板待确认区）要求「用户需在 Photoshop 打开导出 PSD 确认……未看图前 P-09 只能停在待验证」。`change.md`「已知限制」、`proposer.json.target.note`、`critic-round2-notes.md`「5. 未关闭项清单」亦均声明 P-09 状态保持「待验证」、Q9/Q12 仍 open、不标 P-09 完成。
- 结论：「本轮评审通过」是本轮代码变更的门禁结论；「P-09 完成」需业务公差裁决与用户看图，二者不得混淆，材料未混淆。

---

## 改动边界（只读核对，背景）

`git status --short` / `git diff --stat` 显示工作区同时存在并行工作流文件：`src/plugin-service/server.py`、`src/plugin-service/app/ai_cutline*.py`、`src/plugin-web/app/ai_cutline.js`、`docs/01-需求/*`、`agent/rules/*`、`materials/`、`spec/`、其余 `reviews/2026-12-01-*` 目录与 `output/_critic_*.py` 等。`proposer.json.target.scope`、`critic.json.target.scope` 与 `change.md` 均声明本轮范围仅为 `curve_fit.py`、`psd_import.py`（沿用第一轮接线）、`test_psd_contour_regression.py` 及 `reviews/2026-12-01-corner-anchors/` 内产物，其余为并行工作流/前几轮既有未提交改动，不在评审范围。本裁决者据此确认改动边界已被声明并区分，不对其内容作实现层判定（属攻击者第 1/2 轮职责）。

---

## 未关闭项清单

**A. 未关闭的 finding（1 条，P2，不阻断门禁）**
- `CRITIC-CORNER-004`（P2，`status=open`）：`corner_mask` 仍为固定半径实心圆并集（`corner_radius=28` 仍连片），无「是否设计性桥接」判据、无 bridge/notch 保护掩码，仅靠 `min_peak` / `max_peak` / `max_outward` 阈值过滤；已按任务板 Q19 → Q14/Q18 登记 `open` 待业务样例裁决，未擅自关闭（`critic.json` 004 `round2Evidence` (b)、`critic-round2-notes.md`「5. 未关闭项清单」第 1 条）。

**B. 任务板待确认区所有 `open` 的业务问题（均非本轮门禁阻断项）**
- 与 P-09 / 本轮直接相关：**Q9**（用户 Photoshop 复看导出图，`open`，阻塞 P-09）、**Q12**（边角缺失/超出/贴边等度量方法、样本、公差、责任人，`open`）、**Q14**（哪些小缺口应顺过及与尖角/窄凸出的样例区分，`open`）、**Q18**（片内哪些孔必须保留/可滤掉，`open`）、**Q19**（算法常量与 0.688px 残差由实现单方面决定，待 Q12 裁决，`open`）。
- 其余仍 `open`：Q6、Q7、Q8（均阻塞 P-04）、Q10、Q13、Q15、Q16、Q17。
- （Q2–Q5、Q11 为 `closed`，不属未关闭项。）

**C. 已如实登记、未消除的实现护栏级残差（非 finding，不阻断）**
- `pen_out_gt_1` XS +19 / 2XL +1（采样密度效应，`pen_out_max` 未上升）；合成角 0.688px 栅格级向外残差；`boundary_target` ~1.5px 欧氏容差残差；剩余 `corners_gt_1_5`（XS 18 / 2XL 10）。均在 `change.md`、`critic.json` 001/007 `round2Evidence`、`critic-round2-notes.md`「5. 未关闭项清单」第 2 条登记为「不得写成零偏差或已达标」，需在 Q12 公差裁决后复核。
- 全量 51 文件回归 / 8765 服务重启：本轮不在必跑命令与白名单内、未自跑未采信，不作为达标依据（`critic-round2-notes.md`「5. 未关闭项清单」第 2 条）。

---

## 阻断项

**无。** 门禁复算 `blocking = []`、`pendingReview = []`、无未关闭 P0/P1、`accepted_risk` 未使用、三方角色隔离成立、8 条回应闭合、证据链与任务板留痕齐备、完成边界未被混淆。据此判「通过」，不判「返工」。

---

## 结论声明

**本轮代码变更通过独立对抗性评审；P-09 仍为待验证，Q9/Q12/Q14/Q18 未关闭，不得标完成。**

（唯一必要后续动作：由用户按 Q9 在 Photoshop 复看导出图，并由业务裁决 Q12/Q14/Q18/Q19 的度量方法、样本、公差与责任人；在此之前 P-09 不得标完成。此为业务验收动作，不构成本轮代码返工。）

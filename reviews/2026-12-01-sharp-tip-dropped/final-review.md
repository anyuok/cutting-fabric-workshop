# 终审结论 · sharp-tip-dropped（实际实施代码）

日期：2026-12-01。角色：独立 Critic（接续会话），终审对象为**已实施代码**，非撤销前的提案。
裁决依据：用户 2026-12-01 书面裁决「优先贴合尖角」——接受锚点 81→116、尖角附近点变密，授权放宽 `:191` 与 `:204-232` 两处测试口径，锚点预算 100→130。

## 结论

**PASS**：F-01/F-02 按用户裁决置 `accepted_risk`（完整签字字段齐全），F-03～F-08 置 `fixed`。门禁 `node scripts/adversarial-review.mjs --critic reviews/2026-12-01-sharp-tip-dropped/critic.json --out output/sharp-tip-final-gate.md` → **[PASS]，退出码 0**，统计 P0 0 / P1 2（均 accepted_risk）/ P2 6（均 fixed）/ P3 0。

## 1. git diff 逐行审查（与 implementation-spec.md 对照）

- 一致项：`curve_fit.py:195-240` 新增 `_real_tip_apexes`，判据 `180<=area<=864`、`fill<=0.95`、`w<=42`、`h<=30`、`nearCorners>=4`（centroid 25px）、apex 25px、120px 弧长弦≥60；`:243-252` `_drop_short_corner_folds(...,protected_tips=())` 保护跳过；`:464-475` `contour_path` 用已有 `mask` 计算 tips 并接线；`:607-646` `_bridge_small_edge_notches(...,protected_tips=None)` 保护跳过；测试 `:191` 改 `assertLessEqual(close_pairs,16)`、`:204-208` boundary 改未桥接 `binary`。
- 越权检查：未发现 `notch_mask` / `return_notch_mask`，未改 `prepare_pattern_alpha` 三条提前返回，未改 `mask_paths` / `snap_outlying_anchors` / `psd_import.py` 签名与调用；测试改动仅限用户授权的两处。
- 非阻断观察（建议后续小修，不影响本次结论）：
  1. `curve_fit.py:644` 保护条件用的 `area` 是第一个 pocket 循环遗留的**最后一个连通域面积**，不是当前 pocket 的 `area`。本轮对照 `output/critic-final-measure-2026-12-01.json` 的 `bridge_vs_spec.diff_px=0`（XS/2XL 均无差异），未造成实测回归，但属潜在脆弱点。
  2. `:252` fold 跳过条件为 `p2` **或** `p3` 距 tip ≤25px，spec 只写 `p2`；结果更保守，51 项测试通过。
  3. 工作树中 `snap_outlying_anchors:734-772` 的近邻零手柄合并、以及 `.gitignore`/`AGENTS.md`/`README`/`docs`/`launch.py` 等改动早于本次实施（前次会话已存在），不属于本次 sharp-tip 实施范围，本次未触碰。

## 2. 独立复核量测（`output/critic-final-measure-2026-12-01.json`）

- 单测：`Ran 51 tests in 48.515s / OK`（用户复跑 82.85s / OK）。
- XS 前片：锚点 **116**（基线 81）；`alpha边界→路径` max **2.00px**、gt3 **0**、>8px 点 **0**、cluster **0**；`路径→alpha` p95 **0.989**、max **2.0**、gt3 **0**；5 个尖角最近锚点距离 **3.61 / 4.0 / 5.1 / 4.0 / 6.4px**。
- F-02 口径：`:191` 实测 `close_pairs=14`（新阈值 ≤16），`near_tip_20px=1`（原 ≤3 未放宽）、`side_means=46.47/46.53`（原 ≥40 未放宽）；未桥接 boundary `gt3=0, max=1.0`（3px 阈值未放宽）。
- F-01 口径：2XL 前片 `_real_tip_apexes=[]`、锚点 **82**（基线 82）、短钩窗口锚点 **[]**，三反例 pocket area 174/175 被 `area>=180` 排除；2XL 共 14 区域。
- 54MB 拼版 `a9a4d8a6ad49465981e2a98c1a24f0db.psd`：识别 **10 区域**（前片-1…前片-10），13.71s，无异常。
- 门禁：`[PASS]`，退出码 **0**，报告 `output/sharp-tip-final-gate.md`。

## 3. critic.json 状态变更

| ID | 原状态 | 新状态 | 依据 |
| --- | --- | --- | --- |
| F-01 | open | accepted_risk | 用户裁决 + area≥180/fill≤0.95 消除 2XL 反例；approvedBy/approvalEvidence/mitigation/rollbackPlan 齐全 |
| F-02 | open | accepted_risk | 用户授权两处断言放宽；near_tip/side_means 与 3px 阈值未放宽 |
| F-03 | open | fixed | 提议者已撤回「不可分辨」推断；实施不依赖 notch_mask |
| F-04 | open | fixed | 负面证据撤回；实测以实施代码为准 |
| F-05 | open | fixed | 方案撤销，未改 `prepare_pattern_alpha` 返回值 |
| F-06 | open | fixed | 方案撤销，无签名传播；拼版 10 区域正常 |
| F-07 | open | fixed | 新方案已真实实施并经终审重跑，证据等级升为实测实现 |
| F-08 | open | fixed | `diagnosis-sharp-tip-dropped-2026-12-01.md:27` 已补「重要更正 2026-12-01 第二轮」双阶段根因 |

`claim` / `severity` / `repro` 原文未改；未改 `src/`、任务板、`proposer.json`、既有 reviews，未 `git add`。

## 4. 已知限制

1. **其他裁片既有偏离未修**：`门襟外/里-XS` max≈21.2、`后片-XS` 21.378、`左/右袖-XS` ≈20–21、`左右帽-XS` ≈21；与 `proposer-sharp-tip-baseline-2026-12-01.json` 对照，max/gt3 均未恶化（右袖 23.0/256→19.849/127，左袖 22.0/248→20.125/160，后片/门襟持平），属改动前既有问题，不在本次裁决范围。
2. 部分非前片锚点增加（右帽 46→55、右袖 45→60、左袖 49→59），51 项测试与锚点预算（仅前片 ≤130）均通过，但后续若增加逐片锚点闸门需重新评估。
3. 54MB 拼版仅复核区域识别与导入，未逐片跑 `alpha→路径 max≤3px`（implementation-spec §3.5 仍待执行）；如需逐片达标声明须另行量测。
4. `curve_fit.py:644` 陈旧 `area` 变量为潜在脆弱点（本轮 diff_px=0），建议另案改为 pocket 自身 area。
5. F-01/F-02 的 `accepted_risk` 依赖用户书面裁决；若回退到旧口径，需重新取得用户确认（见 implementation-spec.md §6）。

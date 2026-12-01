# Critic 复核说明 · 第 2 轮 · 2026-11-30-blue-anchor-detach

范围：只复核第 1 轮 F-01–F-07，未新增 finding，未改 claim/severity/repro。按 `scripts/adversarial-review.mjs:31-37,74-76,91-94` 把 `critic.json` 从裸数组重写为门禁对象格式，并写入 `verifiedBy` 只对攻击者实际复核过的 fixed 项生效。

## 实际跑过的命令 / 检查

1. `Read`：`reviews/2026-11-30-blue-anchor-detach/critic.json`、`proposer.json`、`proposer-response.md`、`scripts/adversarial-review.mjs:25-90`、`output/proposer-two-state-2026-11-30.{json,py}`、`output/proposer-ink-frame-2026-11-30.py`、`output/proposer-two-state-debug-2026-11-30.py`。
2. `stat -c '%y %n' output/proposal-blue-anchors-2026-11-30.md ...` → 提案正文 mtime 仍为 `17:57:00`，与第 1 轮完全相同；proposer-response.md/proposer.json 为 `18:08`。
3. `grep -n -E '撤回|两态|待修缺陷' output/proposal-blue-anchors-2026-11-30.md` → 无匹配；`sed -n '19p;40p;62p;73p;94p;111p'` 显示第 19/40/62 行原结论逐字未改。`ls output/ | grep -i -E 'proposal|amend|rev'` 只有原提案，无修订版。
4. 写只读脚本 `output/critic-round2-verify-2026-11-30.py`，在 `src/plugin-service` 下执行 `./.venv/Scripts/python.exe ../../output/critic-round2-verify-2026-11-30.py`，输出 `output/critic-round2-verify-2026-11-30.json`：ON flags `[true,true]`、OFF flags `[false,false]`；ON outer_stroke=11.1111、OFF=0.0；到 alpha 外沿 ON 中位 `10.77/10.463/10.63`，OFF 中位 `0/0/0`、p95 `1.0/0.0/1.0`；两版预览 mean RGB `[250.8,250.7,250.7]`、dark<90 计数同为 `167123`；OFF 锚点数前片 463、贴布 4、左袖 357。
5. `python -c` 校验改写后的 `critic.json`：role=critic、identity=`critic-independent-2026-11-30`、7 条 finding 全字段齐备。
6. 门禁：`node scripts/adversarial-review.mjs --critic reviews/2026-11-30-blue-anchor-detach/critic.json --proposer reviews/2026-11-30-blue-anchor-detach/proposer.json --out reviews/2026-11-30-blue-anchor-detach/report.md` → `EXIT_CODE=1`，stdout `[BLOCK] ...report.md`。

## 逐条判定

| ID | 第 2 轮 | 理由 |
|---|---|---|
| F-01 (P1) | **open** | 提议者接受事实、撤回结论并给出三条根因，数字（贴布 24/24、左袖 106/106 >3px）复核为真；但 finding 指向的 `output/proposal-blue-anchors-2026-11-30.md:19` 原结论未改、全文无撤回声明，proposer.json `changedFiles` 自述“待编辑”。缺：修订后的提案正文，或明确以 proposer-response.md 取代正文的声明。附带确认提议者的纠偏正确：其余 8 区并非“约 0px 无偏离”，其中位 0 但 p95 10–11、gt3 16–51。 |
| F-02 (P1) | **fixed** | 提议者实际保存两态 PSD 并关闭 `组 1` 两条 Stroke；我的独立复核确认 flags ON `[true,true]`/OFF `[false,false]`、OFF `outer_stroke=0`、OFF 路径落到 alpha 外沿（中位 0/0/0）、两版预览逐项相同（psd-tools 不渲染效果，未假造视觉帧）。核心缺陷“未执行证伪步骤”消除，TODO:Q2 由本机判定为本样本是图层效果。加 `verifiedBy`。残留的提案正文 TODO 文字同步归入 F-01；OFF 态锚点塌缩归入 F-06。 |
| F-03 (P1) | **fixed** | `proposer.json` 已是对象格式（reviewId/role=proposer/identity/findings，每条含 scripts:7 的 REQUIRED），identity 与 critic 不同；本 Critic 已把 `critic.json` 重写为对象格式并用真实目录名运行门禁，格式导致的 exit=2 不再出现。加 `verifiedBy`。 |
| F-04 (P2) | **open** | 提议者撤销 offset 候选建议，理由（内部深色贴 alpha、二维码/贴布含大量深色、效果宽度可确定性取得）可接受；但 `proposal:62` 原建议仍在，提案正文无“撤回”字样。缺：正文删除该建议，或明确以 proposer-response.md 取代正文的声明。 |
| F-05 (P2) | **open** | 提议者确认并把两条 P1 列为前置阻塞，但不得改既有 reviews；本 Critic 同样不得改 `reviews/2026-11-30-stroke-outset/`。该目录仍只有 critic.json，`:12`/`:24` 仍 open。缺：该次评审的 Critic 复核写回 fixed 并补 report.md。回应里写阻塞只解决披露，不解决门禁状态本身。 |
| F-06 (P2) | **open** | 提议者只补了测试规格，自述“尚未执行、本会话不改 src/”，changedFiles 标“建议新增测试，未执行”。缺：实际测试文件与 CI 运行输出（SKILL.md:69 要求确定性工具优先）。另发现规格自相矛盾：`test_effect_off_state_lands_on_alpha_edge` 断言贴布锚点 ≥12，但提议者与我的复核都显示 OFF 态贴布只有 4 个锚点——按现有数据该测试会失败，需定性为预期红测或修正阈值。 |
| F-07 (P2) | **open** | 提议者给出两态权威边界表，与我复核的两态数据一致；但 `proposal:40` 仍是“权威边界是图层自身栅格 alpha”单一断言，正文无“两态/撤回”。缺：正文按两态表替换第 40 行与第 31–34 行论证，或明确以 proposer-response.md 取代正文的声明。 |

第 1 轮没有发现 P0/P1 遗漏：本轮只核验既有 7 条，未开新战场；两态实验披露的 OFF 锚点塌缩属于 F-02 已记录的回归，被纳入 F-06 的测试规格而非新增 finding；既有 stroke-outset 的两条 open P1 已是 F-05 的内容，不重复开条。

## 门禁结果

- 统计：P0 0 · P1 3 · P2 4 · P3 0；`report.md` 结论 **BLOCK**（1 条 P0/P1 未关闭），阻塞项 F-01（P1，proposal:19）。
- 退出码 **1**，符合 `scripts/adversarial-review.mjs:136` 的预期；未为通过而改任何 status。
- `report.md` 由门禁脚本按指定 `--out` 生成，不由 Critic 手写。

## 自检

未修改 `src/`、任务板、`reviews/2026-11-30-stroke-outset/`，未 `git add`；新增只读脚本和 JSON 只写在 `output/`，本次产物只写在 `reviews/2026-11-30-blue-anchor-detach/`（`critic.json`、`critic-round2.md`，以及门禁生成的 `report.md`）。

# CVM-006 关闭记录（accepted_risk）

- 评审目录：`reviews/2026-12-05-carrier-vector-mask/`
- 执行者：`general-purpose-1 (independent critic, no self-review)`
- 日期：2026-12-05
- 结论：按人工决策登记为 `accepted_risk`；门禁退出码 **0（PASS）**。

## 1. 实测命令

```bash
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2/reviews/2026-12-05-carrier-vector-mask"
"C:/Users/EDY/AppData/Local/Programs/Python/Python312/python.exe" critic-cvm006-verify.py
```

脚本：`critic-cvm006-verify.py`（本次新增，只读，不改业务/测试代码）
输出：`batch-cvm006.txt`
环境：psd_tools 1.27.0，Python 3.12。

门禁：

```bash
cd "E:/Nine_Cats/tailoring-clothes-plugin-v2"
node scripts/adversarial-review.mjs \
  --critic reviews/2026-12-05-carrier-vector-mask/critic.json \
  --proposer reviews/2026-12-05-carrier-vector-mask/proposer.json
# [PASS] E:\Nine_Cats\tailoring-clothes-plugin-v2\reviews\2026-12-05-carrier-vector-mask\report.md
# EXIT=0
```

## 2. 子问题 A：同一裁片变两个 region / 合并布局 3 片变 4 片

**结论：已消除，裁片数不再翻倍。**

| 场景 | 第 1 轮（缺陷态） | 本次实测 | 判定 |
| --- | --- | --- | --- |
| A1 单片导出后重新导入 | regions=2 `[('panel','alpha'),('panel · 路径','vector')]` | regions=**1** `[('panel','alpha',0)]` | 不再翻倍 |
| A2 同一源图层导出 3 片 | regions=4 `[('panel','alpha'),('p0 · 路径','vector'),('p1 · 路径','vector'),('p2 · 路径','vector')]` | regions=**1** `[('panel','alpha',0)]` | 不再翻倍 |
| A3 真合并布局（一个栅格图层内 3 个连通岛 + 3 片承载图层） | regions=4 | regions=**3** `[('panel-1','alpha'),('panel-2','alpha'),('panel-3','alpha')]` | 不再翻倍 |

原始输出（`batch-cvm006.txt`）：

```
[A1] layer_names=['panel', 'panel · L0 · 路径']
[A1] carrier_shaped=[1]
[A1 single-piece] regions=1 [('panel', 'alpha', 0)]
[A1 single-piece] auto_count=1 skipped_layers=['panel · L0 · 路径'] warnings=['自动描边过滤了微小透明孔洞；请检查生产孔洞与缺口']
[A2 three-pieces-one-layer] regions=1 [('panel', 'alpha', 0)]
[A2 three-pieces-one-layer] auto_count=1 skipped_layers=['p0 · L0 · 路径', 'p1 · L0 · 路径', 'p2 · L0 · 路径'] warnings=['自动描边过滤了微小透明孔洞；请检查生产孔洞与缺口']
[A3] layer_names=['panel', '裁片路径', 'p0 · L0 · 路径', 'p1 · L0 · 路径', 'p2 · L0 · 路径']
[A3 merged-3-islands] regions=3 [('panel-1', 'alpha', 0), ('panel-2', 'alpha', 0), ('panel-3', 'alpha', 0)]
[A3 merged-3-islands] auto_count=3 skipped_layers=['p0 · L0 · 路径', 'p1 · L0 · 路径', 'p2 · L0 · 路径'] warnings=['自动描边过滤了微小透明孔洞；请检查生产孔洞与缺口', '检测到合并拼版图层，已按连通域拆成 3 片']
```

承载图层名全部进入 `skipped_layers`，不静默丢失。

对照组 B2（未导出的原始文档）：`regions=1 [('panel','alpha',0)]`、`skipped_layers=[]`，与 A1 结果完全一致 —— 导出再导入后文档报告的裁片与导出前相同。

机制：`app/psd_import.py:427` `suppressed=_carrier_shaped_layers(psd)`，第 429-432 行跳过并记入 `skipped`；第 441 行起的 alpha 回退未被禁用。

## 3. 子问题 B：不再往返用户确认的钢笔路径

**结论：确认为现状，且是被人工决策接受的行为，不是缺陷。**

```
[B] region sources=['alpha'] (alpha 表示自动描边，vector 表示矢量路径)
[B] region name='panel' source='alpha' anchors=4 bbox=(10.0,10.0)-(169.0,89.0)
[B] 导出时用户确认的钢笔路径为 (20,20)-(60,60)；上表 bbox 若不同即证明路径来自 alpha 自动描边而非往返
```

`source='alpha'` 且 region bbox `(10,10)-(169,89)` 与导出时用户确认的钢笔路径 `(20,20)-(60,60)` 不同 —— 路径来源确为 alpha 自动描边，而非往返已确认路径。用户需在插件中重新确认。

## 4. CVM-006 四个 accepted_risk 必填字段

| 字段 | 内容摘要 |
| --- | --- |
| `approvedBy` | 用户（人工决策者） |
| `approvalEvidence` | 用户在 2026-12-05 工作对话中选择「简化为只跳过承载图层（推荐）」，明确放弃「重新导入复用已确认钢笔路径」要求；决策时间点 2026-12-05 |
| `mitigation` | ① 导入侧 `_carrier_shaped_layers` 跳过载体形态图层，裁片数不再翻倍（2→1 / 4→1 / 4→3）② 被跳过图层名进入 `skipped_layers` 不静默丢失 ③ 重新导入路径退回 alpha 自动描边，由用户重新确认 |
| `rollbackPlan` | 从 git 历史恢复导入侧路径归并实现（`psd_import.py` 的 `_path_carriers` 与 `read_regions` 中的 carriers 分支），把 status 改回 `open`，重新走完整对抗性评审（含往返测试） |

`evidence` 字段已更新为本次实测结果（见 `critic.json` CVM-006）。

## 5. verifiedBy 一致性

门禁 `scripts/adversarial-review.mjs:91` 按字符串相等判断复核状态。已逐条核对：critic.json 全部 14 条 findings 的 `verifiedBy` 均与顶层 `identity`（`general-purpose-1 (independent critic, no self-review)`）**完全相同**，无需修改。`proposer.identity` 为 `main-session (proposer)`，与 critic 不同，满足门禁第 76 行。

## 6. 未改动项

- 未修改任何业务代码或测试代码。
- 未修改 `proposer.json`。
- 未新增 finding。
- 除 CVM-006 外未改动任何 finding 的 status；CVM-008 / CVM-009 仍为 `open`（P2，不阻塞）。

# 第四轮上下文隔离 Critic 报告：newtask 方案 v3.1（第三轮修正稿）+ A0 冻结（2026-12-04）

- 评审对象：`output/tests/artifacts/documents/newtask-corner-arc-fidelity-plan-v3.1-2026-12-04.md`（含 §1 对照表 #7–#13 与 §5 冻结锚定）、`newtask-a0-report-2026-12-04.md`、`a0-spec.json`（v1.1，spec_sha256=8d08131a…）、`a0-threshold-freeze.json`（self_sha256=0a221575…）、`curve_fit.py`/`psd_import.py`（HEAD=6cab598，只读）。
- 上下文隔离说明：评审经独立上下文子代理执行（只读，9 次工具调用），与提案会话无共享记忆；评审基准 HEAD=6cab598。
- 评审任务：逐项验证第三轮 P0-1/P1-2..7 是否真正关闭、 hunting 新矛盾、A0 文档-数据一致性。

## 总判定：不批准（无 P0；2 项 P1 + 7 项 P2，均为可一次修正的文档级缺陷。P0-1 的关闭机制实质成立，但一处表述矛盾会在错误读法下复活它）

## Q1. P0-1 span 门控参考几何 — 有条件通过（机制成立，表述矛盾列为 P1-α）

- 执行顺序可复现：`mask_paths`（`curve_fit.py:695`）→ `binary=mask>127`（`:702`）→ `_bridge_small_edge_notches` 填实（`:710`）→ 对填实后 binary `findContours`（`:711`）→ `contour_path` → `raw=_collapse_narrow_valley_outline(raw)`（`:472`）。「填实前 + 塌缩前」折线在 HEAD 下可取（对原始 binary 直接 findContours）。
- 非平凡：填实口袋深度上限 24px（`:615`）、fold 深度 ≥8（`:266`），结构 span 对填实前边界 |signed| 远大于 1.0px，确实被排除；普通边缘 span 不被误伤。
- **P1-α**：方案 §2.2 写「参考几何 = mask_paths 输出后、填实与谷塌缩执行前的折线」——「输出后」与「填实执行前」不可能同时成立（填实发生在 mask_paths 内部 `:710`）。错误读法下结构 span 恒真、P0-1 复活、bridge 口袋保护失效。必须钉死为「填实前 binary（`:702`）+ 每条轮廓塌缩前折线」。

## Q2. CornerRegistry 消费者清单 — 基本完整，1 处遗漏（低风险，P2-5）

逐路径核对结果：`_collapse_narrow_valley_outline`（:307-325/:472）✓、`_collapse_narrow_inward_valleys`（:278-304/:481）✓、`_drop_short_corner_folds`（:243-275/:482）✓、snap 句柄清零链/merge（:798-803/:807-841/:815）✓、`_bridge_small_edge_notches`/`_real_tip_apexes`（:615-654/:195-240）✓、`reinforce_corner_anchors`（:895-1069，hole 跳过 :980-982）✓、`_pull_anchors_to_white_alpha` Stage1（psd_import.py:134-222/:419/:439）✓、`_prune_redundant_anchors`（:225-344）✓；`_merge_segments`（:146）全仓无调用点（死代码）。**遗漏：`_drop_terminal_corner_stubs`（:328-346，调用 `:523`）**——但其删除条件要求 stub 起点与入段近共线（`:338` incoming≥.95，偏转<18°），登记角点为锐角（turn<.5）几何上不可能命中 → 风险低，应显式列入或写明豁免理由。

## Q3. A2 结构点清单 — 不通过（P1-β）

「不得事后增删」锁定条款成立，但第④类「U 底以外的 hole 壁异常段清单」无确定性枚举判据（无代码锚点、无「异常段」定义、无 baseline 运行时识别规则）——第三轮 P1-6 的漏洞在该来源残留。且五类来源遗漏谷塌缩结构（`_collapse_narrow_valley_outline` `:324` 与 `_collapse_narrow_inward_valleys` `:300` 的 midpoint，受 §2.3 第 2 项保护却无 A2 断言）；塌缩 midpoint 在参考几何下可能偏离 >1px，排除后果与断言范围不一致。

## Q4. 预注册声明与回退语义 — 基本通过（P2-4）

回退语义已闭合（§2.4⑤ 与 §4 A5「回退事件=0」一致）。**P2-4**：预注册声明称预算「以 §5 冻结文件 hash 为锚」，但 freeze 只含测量阈值——①登记救回≤2、②节点 baseline+2、④外弓双门不在其中，应指定独立 budget-freeze 文件并落 hash。残留观察：回退事件跨候选迭代累计语义未声明（P2-6）。

## Q5. A0 文档一致性 — 数值高度一致；2 处不一致（P2）

hash 一致（8d08131a…/0a221575…）✓；4XL max_run_px 逐 region 核对确为 7/7 separable（后片1-12 `:708`、1-14 `:830`、1-17 `:952`、1-18 `:1074`、1-20 `:1196`、1-22 `:1318`、1-5 `:1440`）✓；baseline 数值抽查逐位吻合 ✓。**P2-2**：report §1 称 spec「含两条修订记录」而 spec v1.1 有三条（spec:6-22）且 report §2 自身列了三条——自相矛盾。**P2-3**：report §6 与 plan §5 把 4XL「p95/p99」全列 blocker，但 freeze 中 后片1-14 p99 为 criterion（`:773-781`，thr 0.9615，baseline 1.6048）、触发面 p99 为 criterion（`:1505-1513`，thr 1.0，baseline 3.743）——方向偏严不放水，但违背文档-冻结一致性。

## Q6. 修正引入的新矛盾 — P2-1（计数矛盾）等

**P2-1**：§2.3 末段「八处 + 两处……合计 9 项改动点」——8+2=10；清单第 9 项（句柄）非代码位点、第 2 项含两个函数，「一一对应」不成立。另有轻微项：plan §5 门襟外 criterion 漏列 p99（freeze `:55-63` 为 criterion）；`reinforce_corner_anchors` 标注 `:929` 为函数内关键行（def 在 `:895`），可接受。未发现门控参考几何与主基准混用等其他混用问题。

## 全文结论：不批准

**P1（阻断，2 项）**：P1-α（§2.2 门控参考几何取点时机表述矛盾，plan:40 vs plan:20；`curve_fit.py:710-711`/`:472` 证实不可兼得）——P0-1 关闭机制唯一锚点句，必须改为确定性表述；P1-β（结构点清单第④类无确定性枚举判据 + 遗漏谷塌缩 span 来源）——第三轮 P1-6 未完全关闭。**P0：无**（P0-1 关闭机制实质成立；P0-3 保护清单实质完整）。

**P2（建议一并修，不单独阻断）**：1. §2.3 改动点计数 9 vs 10；2. report §1「两条修订」vs 三条；3. 后片1-14 p99、触发面 p99 criterion 归类；4. 预算①②④无 hash 锚载体；5. `_drop_terminal_corner_stubs` 未列清单；6. 回退事件跨迭代累计语义；7. plan §5 门襟外漏 p99。

修掉 P1-α（一句话钉死取点时机）与 P1-β（给第④类判据 + 补谷塌缩来源）后，本方案可进入下一轮快速复审并建议批准。关闭证据见第五轮报告（`reviews/2026-12-04-newtask-plan-v3.1-fast-review.md`）。

---

报告文件 hash（self_sha256，约定同 a0-threshold-freeze.json：对本行之前全部文件字节计算）：`353a046632341e995bd60dd2f885127cd410e20e02267e15212525b53fe15840`

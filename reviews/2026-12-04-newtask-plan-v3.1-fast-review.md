# 第五轮上下文隔离 Critic 快速复审报告：newtask 方案 v3.1（第四轮修正稿）（2026-12-04）

- 评审对象：`newtask-corner-arc-fidelity-plan-v3.1-2026-12-04.md` 的第四轮增量修正（§1 表 #14–#15、§2.2 门控参考几何与结构点清单、§2.3 第 10 项与计数、§2.4 预注册声明与回退语义、§4 A5、§5 p99 归类）、`newtask-a0-report-2026-12-04.md` 对应修正、新建 `a0-budget-freeze.json`、`curve_fit.py` 相关行号、`a0-threshold-freeze.json` p99 数值。
- 上下文隔离说明：评审经独立上下文子代理执行（只读，15 次工具调用），与提案会话无共享记忆。评审性质为第四轮授权的增量快速复审（第四轮结论：「修掉 P1-α 与 P1-β 后可进入下一轮快速复审并建议批准」）。

## 最终判定：批准（无 P0/P1；两条 P2 级备注见末尾）

## C1. 门控参考几何取点时机 — 通过

plan §2.2 已钉死两处取点：①填实前 binary（`curve_fit.py:702`，`binary=np.asarray(mask)>127`；填实在 `:710`）直接 findContours；②谷塌缩前 per-contour 折线（`:472`）。行号与代码实测一致；原文「mask_paths 输出后」表述已移除，并补「禁止以 `:710` 之后或 `:472` 之后轮廓作门控参考」。机制自洽。

## C2. 结构点清单 — 通过

④ 已改机读枚举规则（hole 轮廓 raw 采样中对门控参考几何 |signed|>1.0px 的连续 ≥3 点有序段，自动落盘、无人工挑选）；⑥ 已补入并核实行号（`_collapse_narrow_inward_valleys` midpoint `:300`、`_collapse_narrow_valley_outline` midpoint `:324`）；「断言范围与门控状态解耦」已明确，消除排除 span 与 A2 断言不一致。

## C3. 第 10 项豁免与计数 — 通过

`_drop_terminal_corner_stubs` 定义 `:328-346`、调用 `:523`、`incoming` 条件 `:338`（阈值 `:340` incoming≥.95 and corner<.5）均属实；arccos(0.95)≈18.2° 与「偏转<18°」相符，登记锐角（turn<0.5）不可能命中，豁免成立。计数：条目恰 10 项、代码位点 8+2=10、1 处豁免、§1 表 #3 同步。

## C4. 预算锚与回退累计语义 — 通过（hash 复算受限，见备注）

`a0-budget-freeze.json` 预算①②④与 plan §2.4 逐条一致；③锚定 threshold freeze；`threshold_freeze_ref` 的 spec/self sha256 与 freeze 实际值（`:4`/`:1624`）一致；跨候选迭代累计规则明确。plan 文档 sha256 `FFB2D161…` 与任务给定值一致；本评审工具集无命令执行能力未独立复算（备注 P2-r2）。

## C5. p99 归类更正 — 通过（一处残留措辞）

freeze 实测：后片1-14 p99 baseline 1.604804/thr 0.961538/criterion（`:773-782`）、触发面 p99 baseline 3.742954/thr 1.0/criterion（`:1505-1514`）、门襟外 p99 thr 1.0/criterion（`:55-64`），与 plan §5/report §6 全部一致。残留：report §7 仍有「4XL p95/p99…列为阻塞项」笼统旧表述（P2-r1，已在批准后修正为「p95 及除后片1-14 外的 p99」）。

## C6. 新矛盾检查 — 通过

编号连续（#1–#15+P2 行、条目 1–10、①–⑤）；spec 三条修订与 report §1/plan §5 一致；§4 A5 与 §2.4 累计语义一致（A5 行依赖 §2.4 定义，轻微表述不构成矛盾）；预算 JSON 与 plan 无数值冲突；git_head 三处一致。

## 残留（P2 级，不阻塞批准）

- P2-r1：report §7 笼统 p99 措辞（批准后已修正）。
- P2-r2：plan 终稿 sha256 本环境无法独立复算（授权方 `Get-FileHash` 复核后冻结生效；已于批准后由提案会话复核，终稿含 §6 终态补记后重算为 88E24F30…，与 `a0-budget-freeze.json` 记录一致）。

## 全文结论

方案 v3.1 通过独立对抗性复审：P0-1/P0-3 关闭机制实质成立且表述确定，第三轮与第四轮全部 P1 关闭，A0 冻结与文档一致，A1–A5 判定无掩盖失败路径。可进入 A1 授权流程。

---

报告文件 hash（self_sha256，约定同 a0-threshold-freeze.json：对本行之前全部文件字节计算）：`e54285058125487417090ea995be15aea9b25099bd1d45217133f17cbf4b2604`

# B2 重跑（r2）独立 Critic 复核报告

日期：2026-12-04

## §0 形式声明

本报告由上下文隔离的独立 Critic 会话出具，工具集只读（search_file / search_content / read_file / lsp），未写文件、未执行命令、未计算任何哈希。评审对象清单中标注的 sha256 全部由主会话提供，本 Critic 无法自算复验（含本报告自身的 self_sha256）。约定：「Critic 撰写正文 + 主会话物理落盘与哈希补算」。全部行号证据为 2026-12-04 只读核验时的文件实况。另注：本次核验中 search 工具的 count 输出模式对本仓库返回不可靠的 0 计数，所有结论均基于内容模式（content mode）实际读取的行，不影响核验有效性。

## §1 评审对象清单（含主会话提供 sha256 与实存性）

| # | 文件 | sha256（主会话提供） | 实存 | 本次核验方式 |
|---|---|---|---|---|
| 1 | output/tests/artifacts/data/newtask-b2/b2-threshold-scan-r2.json | 未提供（运行后产物） | 实存（5301 行） | 全文分片读取 + 内容检索 |
| 2 | output/tests/artifacts/scripts/_b2_run_scan_r2.py | b4528c85a4393d751ecbab5c85c70b90520d40adae4d8b99a11d29efb684bf25 | 实存（591 行） | 全文通读 |
| 3 | output/tests/artifacts/data/newtask-b2/b2-run-freeze-r2.json | 未提供 | 实存（44 行） | 全文读取 |
| 4 | output/tests/artifacts/data/newtask-b2/b2-threshold-scan.json（r1） | 未提供 | 实存 | 分片读取 + 数值检索 |
| 5 | output/tests/artifacts/data/newtask-b2/prereg-spec-b2-v1.json | 593c4177…96f63 | 实存 | L95-134 读取 |
| 6 | output/tests/artifacts/data/newtask-b2/prereg-spec-b2-v1-errata-3.json | 8977d0d1…be360 | 实存（52 行） | 全文读取 |
| 7 | reviews/2026-12-04-newtask-b2-errata3-critic.md | 83fdd121… | 实存 | R3-5/6/7/8 段落读取 |
| 8 | src/plugin-service/app/curve_fit.py | 非冻结 | 实存 | 关键调用点读取 |

一致性：判定表 r2 内嵌 hashes.run_script_sha256（r2 表 L13）= freeze 清单 files.run_script_r2.sha256（freeze L8）= 主会话提供值，三者一致；spec/errata1-3/precheck 的表内 hash（r2 表 L7-12）与 freeze 清单（L13-39）逐项一致；git_head 一致（freeze L42 ↔ r2 表 L14）。

## §2 重跑前置逐条核验

**2.1 HEAD 同次重测 A1/A2/A3 —— 实现确认。**
- 时机正确：主流程先跑 HEAD 基线循环（脚本 L296「先于任何候选评估落盘」），`install_candidate` 只在候选扫描循环内调用（脚本 L358-359），HEAD 循环内 `cf` 仍持有模块级捕获的原始算子（L184-185、L208-210 `restore_head` 仅在每轮候选循环末调用，L441）。HEAD 度量时不可能有候选算子残留。
- HEAD 循环对 S_EDGE/S_CORNER/S_ARC 调 `measure_regression(s)`（脚本 L336-338），内部跑 `cf.contour_path`（L276）并落盘 `dev_to_polygon_px` / `corner_apex_anchor_px`（L285-287），字段名与候选行生成路径完全同一函数。
- 判定表实测：head_baseline_and_g1 中 S_EDGE_0/26.5651/45/63.4349/90 的 dev_to_polygon_px = 0.0/0.447554/0.222438/0.256168/0.0（r2 表 L172-195）；S_CORNER_20..90 = 2.000815/1.429695/2.116776/3.214533/3.572677/5.933067/5.473943（L197-251）；S_ARC_150/300/600 = 0.246594/0.201962/0.306133（L253-266）。字段与数值齐全，未跨运行引用旧值（r2 表全程未出现对 b2-threshold-scan.json 的引用；脚本亦无读取该文件的代码路径）。

**2.2 不恶化门逐样本判定（R3-8）—— 实现确认。**
脚本 L398-432：对每个回归样本构造 `no_worsening_check`，含 `metric / head_same_run_value / candidate_value / delta_vs_head_px / worsening_tolerance_px=2e-06 / per_sample_scope=true / head_source="same-run remeasurement (not cross-run)" / pass`（表内样例 L487-494）；delta = round(cand − head, 6)，`pass = delta ≤ 2e-6`（L418-419）；失败 → invalid_reasons（L429-432），且 verdict 逻辑中 invalid_reasons 优先于 SUPPORTED（L510-511），即失败走 invalid run、不判证伪——与 R3-8c 一致。判定表实测 120 条 no_worsening_check（15 回归样本 × 8 个 B），全部 `pass: true`；`"pass": false` 与 `"pass": null` 全文 0 处；`corner_self_check_invalid_reasons`（r1 兼容命名通道）为空（r2 表 L270）。

**2.3 A3（及 A1/A2）逐样本落盘 —— 实现确认。**
脚本 L433-439 对每个回归样本落盘 `abs_threshold_reference = {metric, tolerance_px, value, abs_pass, role:"record-only (errata-b2-3 B2-R3-1/2: A1/A2/A3 降级回归门)"}`，容差 A1=1.0/A2=1.5/A3=1.0 逐字保留（L61），120 条逐样本齐全（表内样例 L496 起、L672-677）。role 字段显式声明仅记录、不影响 admissibility，与 errata-3 B2-R3-3 closure（errata-3 L34）逐字对齐。

**2.4 修订 admissibility 口径 —— 实现确认。**
脚本 L462-490：`per_B_rule = M3 全 true ∧ M4 全 true ∧ M1max ≤1.5 ∧ M2max ≤1.5`（L476-477），A1/A2/A3 不参与（仅作族级 `A1/A2/A3_*_no_worsening` 记录字段，L486-489）；与 errata-3 B2-R3-2 生效文本（errata-3 L27）逐条对应；绝对阈值保留为记录参照见 2.3。注释（L463-464）明示「A1/A2/A3 已按 spec L111 字面移出合取」。

**2.5 与 r1 同款实现 —— 确认。**
双算子包装（脚本 L184-210，max_width=2B、min_flank=500.，与 r1 表 candidate_wrapping 描述一致，r2 表 L30）；角点级自检 B<10 才检查（L453-460，B=10 豁免，同 r1）；G0-REGRESSION 断言（L394-396）；R2-2 处置（L502-507）、V3（L496-500）、R2-1 字段名统一说明（L537-538）。逐字段比对 r1/r2 判定表：`internal_effective_max_width / raw_level_* / corner_level_* / raw_after_points / anchor_count / M1_apex_corner_census_px / M2_apex_final_anchor_px / M1_max_px / M2_max_px / M3_raw_level_triggered / M4_not_triggered_both / v3_discriminative_check / R2_2_declaration / head_baseline_and_g1` 全部同名同构（r1 L330-364、L3183-3204 ↔ r2 L4644-4800、L5263-5284）。唯一预期差异：r1 的族级布尔 `A3_arc`（r1 L3179）在 r2 改名为 `A1/A2/A3_*_no_worsening`（r2 L5248/5249/5259）——此即 errata-b2-3 口径修订本身的体现，非漂移。

**旁证（monkeypatch 有效性，§E 项）**：curve_fit.py 的 `contour_path` 在模块内以全局名调用两算子（curve_fit.py L472 `raw=_collapse_narrow_valley_outline(raw)`、L481 `sharp=_collapse_narrow_inward_valleys(sharp,orientation,len(raw))`，无默认参实参冲突），包装函数以 *args/**kwargs 透传（脚本 L191-201）——运行时按模块 globals 解析，monkeypatch 生效；表内 B=4/6/10 行 raw_level 触发随 2B 单调变化（仅 6 处 true：r2 表 L3521、L4139/4151、L4652/4757/4769）即为候选算子真实生效的机制证据。

## §3 数值核验

**3.1 r2 HEAD 重测 ↔ r1 候选行逐位一致 —— 通过。** r1 判定表候选行（B=0.5 行起，r1 L457-620，且在全部 8 个 B 行重复逐位相同：r1 L457/820/1183/1546…）与 r2 HEAD 重测值（§2.1 所列 15 值）完全一致。与「回归族 collapse 零触发 → HEAD=候选输出」的结构解释自洽：r2 表内回归族 raw/corner triggered 全 8B 均为 false（全部 6 处 true 均属 FEATURE/TIP，见 §2.5 旁证），且 r2 候选行数值与 HEAD 同值（delta 全 0.0，见 3.3）。

**3.2 关键行门值 —— 通过。**
- B=6.0 行：M3=true（r2 L4626）、M4=true（L4627）、M1max=M2max=1.0（L4628-4629）、A1/A2/A3 no_worsening 全 true（L4630/4631/4641）、admissible=true（L4642）；行内 TIP_W8/W12 均 M3=true（L4145/4157）、CTRL 两个均 M4=true（L4169/4181）。
- B=10 行：FEATURE_W20 raw_level triggered=true（L4652，raw_level_points_removed=19，L4653）、M1_max_px=20.024984（L4666）与本表 HEAD 基线 M1_head_max_px=20.024984（r2 L65）同次运行逐位一致——R3-6 处置的账目更正已在判定表内自洽落地（r2 表 clarifications R3_6，L43）；其余 FEATURE 未触发、M1=1.0（L4669-4751）；m3_tip_all_triggered=true、M1max=20.024984>1.5 → admissible=false（L5244-5260）。M1/M2/M3 取值集合与 r1 完全相同（r1 L3185-3196 ↔ r2 L5265-5276）。
- B≤4.0：m3_tip_all_triggered 全 false（r2 L918/1536/2154/2772/3390/4008），M3 行内值单调（TIP_W8 于 B=4 首触发 L3521，TIP_W12 于 B=6 首触发 L4151），与 short_px 7.071068/11.045361（r2 L151/160）及 r1 行内模式（r1 L2801 起 m3=true 仅 B=6/10）一致。

**3.3 delta 与 abs 混合状态 —— 通过。** 全文 120 条 `delta_vs_head_px` 全部为 0.0（非零/负值/null 模式 0 命中；样例 L490/519/548/577/606/636/666/696/726/756/786/816/845/875/904 等），head_same_run_value 与候选值逐位相同，全部 ≤2e-6。abs_threshold_reference：S_EDGE/S_ARC 全 true（值 ≤0.4476 ≤1.0）；S_CORNER 中 6 条 false（值 2.000815~5.473943 > 1.5，样例 L646/706/736/766/796/826）、1 条 true（S_CORNER_30，1.429695 ≤ 1.5 → abs_pass=true，r2 L672-676）。注意：本次核验实测 S_CORNER 并非「全 false」——S_CORNER_30 的 1.429695 恰低于 1.5，abs_pass=true；这是「混合状态如实落盘」的正确实现（abs_pass 由 value≤tol 机械推导），不构成缺陷，但任务方预期描述「S_CORNER 全 false」应更正为「S_CORNER 6/7 false、S_CORNER_30 true」。abs 状态未影响任何 admissible 判定（脚本 L476-477 合取式中无 A 项）。

**3.4 verdict/chosen 生成逻辑 —— 与 r1 同款、如实。** chosen = max(admissible)（脚本 L509；choice_rule 注明 spec L117，r2 表 L5288）；verdict 三分支 invalid→falsified→supported（L510-515）。r2 实测 admissible_B_px=[6.0]（L5285-5287）、chosen_B_px=6.0（L5289）、verdict=HYPOTHESIS_SUPPORTED（L5290）、stop_conditions_triggered=[]（L5291，与 SUPPORTED 分支一致，脚本 L569-573）。V3 pass=true（L5278）、g1_failures=[]（L269）、invalid_reasons=[]（L270）、A2_counted_samples=7 个 S_CORNER 全集（L308-316，与 mech 全部 apex_inside_span=true 的计入口径一致，L271-307）。

## §4 预期对照与 r1 产物保全核验

- **预期对照**：admissible={6.0} 与 spec L115 expected_structure「预期可采纳 B ⊆ {6.0}」逐字一致（spec 文件实读 L115：M3 下界 W=12⇒B≥6，M1/M2 上界 W=20⇒B<10）；B=6 通过修订四门、B=10 被 M1=20.024984 拒绝、B<6 被 M3 拒绝，边界行为与预注册预期结构完全吻合。修订后结果与复审报告的预测性论证一致（critic 报告 L38「修订是预测性的而非拟合性的」）。
- **r1 产物保全（文件级）**：r1 判定表 verdict 仍为 HYPOTHESIS_FALSIFIED（r1 L3208）、chosen_B_px 仍为 null（L3207）、admissible_B_px 仍为 []（L3205）、stop_conditions 仍为证伪路径（L3209-3211）。r1 的回归族候选值、M1/M2 head 基线（r1 L40-124）与 r2 逐位一致，比对基础完好。r2 脚本落盘新文件、无覆盖 r1 的代码路径（脚本 L55 OUT_TABLE 指向 -r2.json；r1 表内亦无 rerun 字段混入）。与 errata-3 no_modification_declaration（errata-3 L51）相符。
- **rerun_prerequisites 全约束对照（errata-3 L50）**：同一 grid 未增删（r2 表 L16-25 = 脚本 L59）；双算子包装与角点级自检不变（§2.5）；新文件落盘 ✓；A1/A2/A3 逐 B 落盘 + HEAD 对照 + 不恶化断言 ✓（§2.2/2.3）；结论边界字段原样保留（r2 表 L5292 = 脚本 L574-576，与 r1 L3212 同文）；机器 verdict 如实（DEV-4）✓。

## §5 R3-5/6/7/8 归档核验

| 项 | 复审定义出处 | r2 脚本 docstring | 判定表 clarifications | 实现落地 |
|---|---|---|---|---|
| R3-5（A1/A2/A3 恒定性无 B=10 例外） | critic 报告 L100-104 | L25「R3-5 澄清：A1/A2/A3 恒定性无 B=10 例外；B=10 变化的是 M1/M2」 | r2 表 L42 同文 | 一致 ✓ |
| R3-6（M1 证据改为 B2 表内 HEAD↔B=10 对照） | critic 报告 L106-110 | L26-27 同义改写 | r2 表 L43 同文 | 表内自洽：HEAD M1_head_max_px=20.024984（r2 L65）↔ B=10 M1_max_px=20.024984（L4666），逐位一致 ✓ |
| R3-7（L148 引用按 P2-5 改述版同等成立 + 条目序号更正归档） | critic 报告 L112-116 | L28-31 完整转述 | r2 表 L44 同文（含「第 3 条实为第 2 条」更正）✓ |
| R3-8（不恶化门三点显式化） | critic 报告 L118-121 | L14-18 三点 a/b/c | r2 表 L34-45（scope=head_source/tolerance/on_failure）+ L45 | 逐样本判定 + 同次重测 + 超差 invalid run，全部实现（§2.2）✓ |

四项 P2 均已在脚本 docstring 与判定表 rerun_prerequisites_note.clarifications（r2 表 L41-45）双重归档，且 R3-6/8 有数据级落地，非仅声明级。归档完整。

## §6 新发现

### R2RUN-1（P2-备忘级）：delta 四舍五入到 6 位小数使不恶化门有效容差上界略大于 2e-6

- **证据**：脚本 L418 `delta = round(cand_v - head_v, 6)`，容差判定 L419 `delta <= 2e-6`。真实差值落在 (2e-6, 2.5e-6] 区间时可能被舍入为 2e-6 而误判 pass；反向地，真实差值 <5e-7 被吞为 0.0。
- **影响**：本次运行 120 条 delta 全为精确 0.0，无任何实际影响；仅在未来跨运行噪声逼近容差时有 ≤5e-7 的判定模糊（方向：可能漏报一次本应 invalid run 的劣化；处置路径 errata、不判证伪，后果非证伪级）。
- **处置建议**：无需改已落盘产物；后续同类脚本保留全精度差值参与比较（或同时落盘未舍入差值），即可消除。

### R2RUN-2（P2-备忘级）：invalid_reasons 复用 r1 字段名 `corner_self_check_invalid_reasons`，语义标签窄于内容

- **证据**：脚本 L558 将综合 invalid_reasons（现含 G0-REGRESSION、no-worsening 失败、角点级探针三类）写入键名 `corner_self_check_invalid_reasons`（r2 表 L270，本次为空）。
- **影响**：本次为空，无实际影响；若未来不恶化门失败触发 invalid run，错误记录将挂在「角点级自检」名下，读取方可能误判失败通道。属 r1 兼容命名的遗留。
- **处置建议**：后续脚本拆分或更名该字段（如 `invalid_reasons` + `corner_self_check` 分列），并附迁移说明；不必追溯本次产物。

其余专项对抗性排查结论（无发现级问题）：(a) HEAD 重测确在 restore 状态（脚本执行序 L296→L341 先于 L358 install_candidate，且 L184-185 捕获在模块加载时完成）；(b) install_candidate 不可能在 HEAD 度量时生效（monkeypatch 时机 + curve_fit.py L472/L481 全局名解析验证，机制证据见 §2.5 旁证）；(c) A2 counted 样本口径从 r1「仅 counted 样本参与门布尔」变为 r2「全部 7 个 S_CORNER 逐样本不恶化判定」——本次 counted 集恰为全集（r2 L308-316），两口径在本次数据下取值相同，无影响；(d) S_CORNER 自身 dev_to_polygon_px 已双态落盘但不进入其不恶化度量（metric=corner_apex_anchor_px，脚本 L399-400）——与 spec L106 A2 定义一致，属覆盖面说明非缺陷；(e) 无分支返回 `head_source` 字符串不一致（L413 vs L427）的微小差异，仅出现在不可达的 None 分支记录中，不影响判定。

## §7 结论

重跑忠实执行了用户授权前置与 errata-b2-1/2/3 合读基线：HEAD 同次重测字段齐全且不跨运行引用（§2.1）、不恶化门逐样本三点显式化实现到位（§2.2）、A1/A2/A3 逐样本绝对阈值以 record-only 身份如实落盘（§2.3）、admissibility 严格采用 M3∧M4∧M1≤1.5∧M2≤1.5 修订口径（§2.4）、与 r1 的机制实现与字段名同款（§2.5）。数值层面 r2↔r1 回归族逐位一致、B=6.0 全门通过、B=10 被 M1=20.024984（与同次 HEAD 基线逐位一致）正确拒绝、delta 全零、verdict/chosen 生成逻辑与 r1 同款如实（§3）。admissible={6.0} 与 spec L115 预注册预期结构一致，r1 冻结产物字段未被触碰（§4）。R3-5/6/7/8 四项 P2 全部归档且 R3-6/8 有数据级落地（§5）。新增两项 P2-备忘级发现（R2RUN-1/2）不阻断、不构成 P0/P1。

**B2 达到结案候选状态（无未关闭 P0/P1）**；verdict=HYPOTHESIS_SUPPORTED、chosen_B_px=6.0 为合读基线下的正确产物。按授权条款六.3 的结论边界（r2 表 L5292）：本通过仅代表 H_valley_topology_bounded 在本协议下成立，不代表修复通过、不代表绝对几何误差达标；_smooth_open(r=9) 平滑域机制问题仍按 B2-R3-4 保持独立开放（S_CORNER apex 偏差已在 r2 表逐 B 持续监控落盘）。

独立 Critic（上下文隔离）签发 —— 判定：重跑忠实执行授权前置与合读基线，verdict=HYPOTHESIS_SUPPORTED / chosen_B_px=6.0 为正确产物，B2 达结案候选状态（无未关闭 P0/P1，新增 2 项 P2 备忘不阻断）

（self_sha256 由主会话按约定补算）

报告文件 hash（self_sha256，约定同 a0-threshold-freeze.json：对本行之前全部文件字节计算，去除末尾一个 CRLF）：bf29871ee59f4c85f06d8a71b78f44fef7bcfb5dc51b0528c0f7187ff0115e67

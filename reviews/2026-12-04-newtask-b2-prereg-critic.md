# B2 预注册独立 Critic 报告（重做确认轮）

日期：2026-12-04

## §0 上下文隔离与形式声明

1. 本报告由一个与主会话上下文隔离的独立 Critic 会话作出；Critic 工具集仅为只读检索（search_file / search_content / read_file / lsp），无写文件与执行命令能力，未运行任何脚本、未计算任何哈希。
2. 分工声明：本报告正文由 Critic 撰写；物理落盘（reviews/2026-12-04-newtask-b2-prereg-critic.md）与全部 sha256 补算由主会话完成。评审对象的 sha256 均由主会话提供，Critic 只读无法自算，仅核验了文件实存性与内容。
3. 如实说明：此前两轮 Critic 报告（首轮 CONDITIONAL APPROVAL：P1×4 + P2×7；其后的确认轮）因主会话上下文压缩未能物理落盘（Critic 已核实 reviews/ 目录下不存在任何 `*b2*` 文件）。本报告不转录其内容，而是以 errata-b2-1 所载的发现描述为唯一凭据，逐条独立重验其描述是否与规格/产物/源码对得上、关闭措施是否逻辑闭合，并做全新对抗性审查。
4. errata 自述不作为证据：凡 errata 声称「已改述 / 已增加 / 已引用」之处，Critic 一律核对冻结规格原文与留存产物后独立判定。

## §1 评审对象清单（sha256 由主会话提供，Critic 只读无法自算；实存性由 Critic 核验）

| # | 文件 | sha256（主会话提供） | 实存 |
|---|---|---|---|
| 1 | output/tests/artifacts/data/newtask-b2/prereg-spec-b2-v1.json | 593c4177656d5e2311cd87b04d11e0015eeeb9e7ff6b0c2be41e2e3014a96f63 | ✓（17.89 KB，全文 172 行已通读） |
| 2 | output/tests/artifacts/data/newtask-b2/prereg-spec-b2-v1-errata-1.json | ac6a784888ffdbe5d32f345794a68f5f31dfba58a1b1a1979c94d0f7e1105787 | ✓（7.04 KB，全文已通读） |
| 3 | output/tests/artifacts/data/newtask-b2/trigger-precheck.json | 3f5a41474257c68bbc5d7917bc9e4957bfdc285fb8f38f28b1a536b4cbf06efa | ✓（全文已通读） |
| 4 | output/tests/artifacts/data/newtask-b2/trigger-precheck-tip.json | f3123c3df8db3dec03d4240fab02beffbcf9aeb5e8e039a06617b0831e37666c | ✓（全文已通读） |
| 5 | output/tests/artifacts/scripts/_b2_trigger_precheck2.py | b6c4653adbb80ca38b926cfc0c94248297dedbe8cf4b4addd5dafafba43fa6cb | ✓（全文已通读） |
| 6 | output/tests/artifacts/scripts/_b2_trigger_precheck3.py | 2d7852a875a57da2d8c4d76b19e2559675d64803f295752c34bd19ae75029538 | ✓（全文已通读） |
| 7 | output/tests/artifacts/scripts/_b2_diag_bridge.py | e38489f95aa48e5a28178db4903dc627928670d51bea5232a85b625da4f234b6 | ✓（全文已通读） |
| 8 | output/tests/artifacts/scripts/_b2_diag_vapex.py | a69f64d1a5ac038bd7e6ff985e262c8d86fed209e3b8bd6cc25be472cec19d8d | ✓（全文已通读） |

父证据文件实存性（规格 parent_evidence，spec L18-25）：

- output/tests/artifacts/documents/newtask-b0-rootcause-reverify-2026-12-04.md — ✓ 存在
- reviews/2026-12-04-newtask-b0-rootcause-critic-r3.md — ✓ 存在
- output/tests/artifacts/data/newtask-b1/prereg-spec-v1.json — ✓ 存在
- output/tests/artifacts/data/newtask-b1/prereg-spec-v1-errata-1.json — ✓ 存在（Critic 已通读，D1/D2/V3/DEV-1..7 均在）
- output/tests/artifacts/data/newtask-b0/diagnostic-completion.json — ✓ 存在
- output/tests/artifacts/data/newtask-b0/production-caliber-retest.json — ✓ 存在

## §2 errata closures 逐条核验（B2-P1-1..4）

### B2-P1-1 —— CLOSURE CONFIRMED

- critic_finding 描述与规格原文对得上：规格 L114 admissibility.per_B_rule 确为「…（全部 FEATURE/TIP/回归样本）」，而 M1/M2 定义域为 FEATURE 族（spec L86/L92）。若 M1/M2 施加于 TIP 族：TIP（W=8/12）在候选 B≥4 下必然触发塌缩（M3 要求，spec L98），塌缩删 apex 段使 M1(TIP)≈W px > 1.5 → 可采纳集按构造为空。发现描述成立。
- 关闭是否闭合：errata L12-13 的 amended_rule 将 M1/M2 限定 FEATURE 全样本、M3 限定 TIP 全样本、M4 限定对照、回归限定回归族，逐族判定后取与。逻辑上消解构造性空集：TIP 触发塌缩不再反噬 M1/M2。逐族作用域内部自洽（M3 只要求触发、不以塌缩后拓扑计分，与「真值=平段中点」语义一致）。
- 保留意见见 NEW-2：该 amended_rule 仅存在于 errata 文本，冻结规格 L114 原文未变，而规格 L169 run_script_must 只写「实现本规格逐条」，存在执行者只读规格而复发病灶的通道。

### B2-P1-2 —— INSUFFICIENT（关闭通道不完整，详见 NEW-1）

- critic_finding 描述属实：curve_fit.py:472 确为无条件调用 `raw=_collapse_narrow_valley_outline(raw)`（L463 签名无 max_width 形参，L472 裸调用），「先手工候选塌缩→原样调 contour_path」时内部 HEAD collapse 仍删平段，发现成立。
- errata L18 的关闭（monkeypatch 使 L472 内部调用即候选算子 + 落盘 internal_collapse_effective_max_width 与 per-sample collapse_triggered）与 L19 自检（B<10 时至少一个 FEATURE 样本 internal collapse 不触发）对 **L472 通道**是闭合的。
- 但关闭不完整：contour_path 内部存在**第二处 collapse 通道**——curve_fit.py:481 `sharp=_collapse_narrow_inward_valleys(sharp,orientation,len(raw))`，该算子（定义 L278-304）默认 max_width=100./min_flank=500.，对相邻**角点对**做与 L472 完全同构的合并（inward 符号条件 L294、宽度门 L295、flank 门 L296，替换为中点角点 (p0+p1)/2，L300）。errata 的包装要求与自检均未覆盖该算子。后果见 NEW-1（P1）：候选 B<10 下 M2 构造性失败 → 可采纳集为空 → 假证伪。

### B2-P1-3 —— CLOSURE CONFIRMED

- critic_finding 描述属实：规格 L88 M1.head_evidence 声称「预检实测 HEAD：W=20→20.02px … W=100→100.1px」，Critic 通读 trigger-precheck.json（v2）全文确认：FEATURE 五样本仅有 apex_pre 与 baseline_contour_path.apex_metric 字段，无任何塌缩后角点普查（apex_post 类）字段；W=20..100 的 20.02..100.1 数值不存在于任何留存产物。
- 关闭可执行且凭据真实：errata L24 改述出处为「依据 W=8/12 实测外推」——8.062258（trigger-precheck-tip.json L53）与 12.041595（同文件 L78）确实存在；「首轮预检曾实测后被 v2 覆盖」一项无法复核（v1 产物未保留），但改述已不再依赖该项，仅作账目缺失声明，可接受。
- execution_requirement 已落字：errata L25「执行脚本在 admissibility 评估前先落盘 FEATURE 全族 HEAD M1/M2 基线字段」，构成执行前置。闭合成立。

### B2-P1-4 —— CLOSURE CONFIRMED（实质闭合成立，措辞有一处不实，见 NEW-2）

- critic_finding 描述属实：规格 L106 regression 仅给阈值与指标名（A1_edge_stair_removal_px 等），未声明测量口径；B1 errata-1 D1（prereg-spec-v1-errata-1.json L12-19，fix 见 L18）确认原口径（锚点到单边真值线）按构造等于板厚 120px 而失效，修正口径为「最终锚点到完整解析多边形边界的最大距离」。B2 运行脚本为全新实现，D1 复发通道真实存在。
- 关闭实质成立：errata L30 将回归口径冻结为 errata-1 D1 修正口径；Critic 核对 b1 errata-1 L12-19 内容与该引用一致，parent_evidence（spec L22）已登记 b1 errata-1 及其 sha256。
- 不实处：closure 末句「同时在规格 prerequisites 引用 errata-1 全文（f062da6f…）为口径依据」——冻结规格 prerequisites（L168）原文并无该引用，冻结件不可增补；该引用实际只存在于 errata 自身与 parent_evidence。实质闭合不受影响，但措辞声明了未发生的动作（归入 NEW-2）。

## §3 P2 处置逐条核验（B2-P2-1..7）

| id | errata 处置是否与规格原文对应 | 是否可执行 / 是否已写为 execution_requirement | 判定 |
|---|---|---|---|
| B2-P2-1 | 对应 spec L100 M3「W=12 ⇒ B >= 6」与 grid 下界；余量风险真实（tip 产物未落盘 W=12 的 short_px，仅 errata 引 ~11.045px 口头值） | 可执行；处置明确「执行脚本逐 TIP 样本落盘 short_px；B=6 失败回用户裁决，不得直接宣称证伪」——落在 errata 文本，属执行要求，可执行 | CONFIRMED |
| B2-P2-2 | 对应 spec L81「collapse 在这三族上不触发」的无门断言 | 处置新增 G0-REGRESSION 门（errata L35），与 G1 同级 invalid run；已具备可执行语义。注意：该门仅存在于 errata，规格 mechanism_self_check_gates（L108-112）无此条——依赖 NEW-2 的合读前提 | CONFIRMED（附 NEW-2） |
| B2-P2-3 | 对应 spec L35「删点位移上界…偏差无界」措辞矛盾 | 纯文本改述（errata L36），无需执行动作；改述后的表述（无固定保真界、随参数增长、HEAD 上界 50px）与 curve_fit.py:320-324 事实一致 | CONFIRMED |
| B2-P2-4 | 对应 spec L92-95 M2 条目；「真实 U 底最终锚点 1.414214px 会通过」与本 Critic 无法直接复核（真实数据不在本轮范围），但补记「仅作冗余门槛、主判据 M1」与 spec L94-95 既有定位一致 | 纯文本改述，可执行 | CONFIRMED |
| B2-P2-5 | 对应 spec L148 scope_exclusions 第 3 条（原称「由回归 A3 与执行阶段真实验收覆盖」）；改述+登记 DEV-B2-1 | 文本改述 + 登记；但 DEV-B2-1 的 evidence 本身不可复核（见 §4 / NEW-3）。处置「不阻断 B2」合理，登记项的 evidence 须按 NEW-3 降级改述 | CONFIRMED（附 NEW-3） |
| B2-P2-6 | 对应 spec L136 incidental_findings（slant 变体不触发、真实尖端角 46.8°/61.5°） | 处置称「execution_requirements 增加『斜壁尖端角点存活检查』」——又是宣称对冻结规格字段增补，实际仅存于 errata 文本（同 NEW-2）；清单项本身可执行 | CONFIRMED（附 NEW-2） |
| B2-P2-7 | 对应收敛要求第 1 条张力（user_constraints spec L14） | 纯文本补写（errata L40），论证结构成立：B2 有预注册预测（L115 可采纳 B⊆{6.0}）、证伪规则（L43/L117）、反退化解门（M3/L98-100）与判别力门（V3/L111），与「对已证伪假设做阈值重调」有本质区别；该补写仅存于 errata（同 NEW-2） | CONFIRMED（附 NEW-2） |

## §4 DEV-B2-1 evidence 出处核验（明确 CTRL_V_apex 是否留存）

结论：**CTRL_V_apex 未在任何留存产物中出现，DEV-B2-1 的 evidence 字段引用失实（确认上一轮 N-1，并加重）**。逐项：

1. trigger-precheck.json（v2）全文 540 行中样本集合为：S_VALLEY_B2_W20..W100、slant30、slant45、CTRL_WIDE_W140、CTRL_SHALLOW_wall400_W60、**CTRL_POINT_V**（L507-538）。无 CTRL_V_apex。对 output/tests/artifacts 目录检索 `CTRL_V_apex` 零命中。
2. 「CTRL_V_apex bridged_changed=true」不成立：v2 全部样本 `bridged_changed` 均为 false（含 CTRL_POINT_V，L509）；对 data 目录全部 JSON 检索 `"bridged_changed": true` 零命中。errata L46 的 evidence 第一个引用指向不存在的字段值。
3. 「_b2_diag_bridge.py 输出（changed bbox x983-1018 y1201-1214）」与 261px：该脚本（L20-24）确会打印 changed 像素数与 bbox，但其输出仅进控制台，data/newtask-b2 目录仅 4 个文件（规格、errata、两个预检 JSON），无任何诊断输出落盘；对 artifacts 检索 261/bbox 值无 b2 相关命中。该数值不可复核。
4. 新发现的矛盾点：errata L45 与规格 incidental_findings（L134-137）声称 bridge 会把点状/尖 V 当缺口口袋填充（261px），但**留存的 CTRL_POINT_V 记录 bridged_changed=false**（L509），而 _b2_diag_bridge.py 用的几何（顶点恰为整数 (1000,1200)，脚本 L12-15）与预检 CTRL_POINT_V（W=0.0001 舍入后同为 1000，precheck2 脚本 L139-140）理应栅格化出相同 mask。两处结果为何不同（浮点舍入路径或样本差异）无法从留存产物判断——该机制主张当前不可复现。
5. 处置影响评估：DEV-B2-1 为「登记待办、不阻断 B2」，且尖 V/bridge 填充明确在 scope_exclusions（spec L146-147）之外，不影响 B2 假设判定链。但登记项的 evidence 必须按 NEW-3 改述，否则登记账目自身失实。

## §5 新发现

### NEW-1 contour_path 内部第二处 collapse 通道（_collapse_narrow_inward_valleys）未被 B2-P1-2 包装闭包覆盖 → 可采纳集按构造为空 → 假证伪

- 严重级：**P1**（与 B2-P1-1/P1-2 同类：判定链构造性失效）
- 证据：
  - curve_fit.py:481 `sharp=_collapse_narrow_inward_valleys(sharp,orientation,len(raw))`——contour_path 在角点层面**再次**调用 collapse 类算子，实参不透传 max_width，取默认 100.（定义 L278，条件 L294-296 与 L472 算子完全同构：inward 符号 + |short|<=max_width + 两 flank>=500，合并为中点角点 (p0+p1)/2，L300）。
  - trigger-precheck.json 自身即为其触发证据：FEATURE 样本的 pair_sign_evidence（如 W20：short_px=19.026298、incoming_px=600.000833、outgoing_px=599.0、cross0/cross1>0、orientation=-2548001、all_conditions=true，L32-40；W40/60/80/100 同构，L89-96/L146-153/L203-210/L260-267）正是 L481 所需全部条件的实测值。
  - 推演：候选 B<10 时 L472（已包装为 2B）不触发 → raw 保留平段 → `_sharp_corners(raw)` 输出两 apex 为相邻角点 → L481 以 HEAD 默认 max_width=100 合并该角点对 → 最终锚点被放置于中点 ((1010,1201)+(990,1200))/2≈(1000,1200.5)，距 apex0 ≈10.01px（W=20）至 ≈50px（W=100），全部 > M2 阈值 1.5px → M2(FEATURE) 对 grid 中一切 B 构造性失败 → admissible 集为空 → H_valley_topology_bounded 被假证伪。
  - errata L19 的自检无法拦截：该自检以「internal collapse 不触发」为据，若按 L472 的 raw 长度变化度量（预检脚本同款口径，_b2_trigger_precheck2.py L104-105），包装生效时自检通过，而 L481 通道照常删角点。
- 影响：即使 B2-P1-2 关闭被忠实实现，判定结果仍是构造性空集；预注册的决定性路径失效。
- 建议处置：另立 errata-b2-2（或 errata-b2-1 增补修订）：(a) 候选包装须同时替换 `cf._collapse_narrow_inward_valleys` 的 max_width 为 2B（或包装函数同时覆盖两算子）；(b) 自检升级为逐 FEATURE 样本断言「corner 级合并未发生」（如塌缩前后 `_sharp_corners` 角点数不变 / apex 对仍为相邻两角点）；(c) 判定表落盘 corner 级 collapse_triggered 字段。

### NEW-2 errata 多处 closure/disposition 宣称对冻结规格文本「增补/引用」，物理上未发生且未声明优先级；run_script_must 未合读 errata，存在关闭措施复发通道

- 严重级：P2
- 证据：errata L30（「在规格 prerequisites 引用 errata-1 全文」——spec L168 无此引用）、L39（「execution_requirements 增加…」——spec L167-171 无该项）、L40（「essential_difference_vs_H_angle_v3 末尾补…」——spec L38 原文无该句）；同时 spec L169 run_script_must 只写「实现本规格逐条（…）」，全篇未提 errata-b2-1。冻结规格 L114 原文（「全部 FEATURE/TIP/回归样本」）与 L472 裸调用事实均未变。
- 影响：若执行脚本实现者只读规格不读 errata，B2-P1-1 的作用域冲突与 P1-2 的组合方式缺陷将原样复发。errata L7 引 DEV-1 先例（冻结件偏离以版本化 errata 记录）隐含 errata 优先，但语料内无一句显式 precedence 声明。
- 建议处置：落盘本报告后，在 errata（或其后续 errata）增加一条 precedence 声明：「errata-b2-1 的 closure/amended_rule/p2_dispositions 对 target_spec 对应章节构成生效修订，执行以 spec+errata 合读为准」，并将 run_script_must 的解释基线显式写为「本规格 + errata-b2-1」。

### NEW-3 DEV-B2-1 与 incidental_findings 的 bridge-尖V 证据不可复核，且与留存 CTRL_POINT_V 的 bridged_changed=false 矛盾

- 严重级：P2（确认上一轮 N-1 并加重；不阻断 B2 判定链，因该机制在 scope_exclusions 之外）
- 证据：见 §4 第 1-4 项（CTRL_V_apex 零留存、bridged_changed=true 零留存、261px/bbox 仅控制台输出、CTRL_POINT_V L509 bridged_changed=false 与主张矛盾）。
- 影响：登记账目（errata registrations L42-49）的 evidence 字段失实；若后续为尖 V 立项，其唯一「实测」依据不可复现。
- 建议处置：errata 将 DEV-B2-1.evidence 改述为「控制台诊断输出，未落盘（_b2_diag_bridge.py L20-24 print）；留存 CTRL_POINT_V 记录 bridged_changed=false，与诊断主张的成立条件差异未定」；后续承接时先重跑诊断并落盘 JSON 再引用。

### NEW-4 V3 判别力门与 M4 的字面冲突：M4 按构造在全部 B 上恒 true，字面执行 V3 将把 M4 逐出 admissibility 或判 invalid

- 严重级：P2
- 证据：spec L111 V3：「每个用于 admissibility 的度量在 (grid × 样本) 上必须产生 >=2 个不同取值；取值完全相同的度量不得作为区分 B 的依据」；spec L114 与 errata L13 的 per_B_rule 均包含 M4（WIDE/SHALLOW 不触发）——M4 是设计上的常量门（任何 B 下均为 true）。V3 对 A1/A2/A3 明文给了「回归门豁免」，对 M4 未豁免。
- 影响：字面执行会产生规格内部矛盾（M4 既在 admissibility 又违反 V3）；存在执行脚本实现者据此报 invalid run 或擅自去掉 M4 的两个错误方向。
- 建议处置：errata 补一句「M4 与回归指标同为门（gate），不参与 B 的判别，豁免于 V3 的取值多样性要求」。

（其余对抗性检查未构成发现：栅格化链/contour_path 参数与生产一致性的断言逐条核实成立（见 §6 前置说明）；G1 的 removed=W-1 与预检实测（19/39/59/79/99）一致；W=4 排除依据与 tip 产物字段一致（字段名 pre_sharp/adjacent_pair 与 spec L70 的 pre_sharp/adjacent 措辞有无关紧要的微差）；阈值来源、真实数据禁用、不拟合真实 FP 残差、与 H-角-v3 本质区别声明均在；M2 HEAD 基线「全族 2.0px」与预检逐样本 max=2.0 一致。）

## §6 结论

源码断言核验汇总（全部成立）：`_collapse_narrow_valley_outline`（curve_fit.py:307-325，触发条件 L320-322：cross0*orientation<0 ∧ cross1*orientation<0 ∧ |short|<=max_width ∧ 双 flank>=min_flank，替换中点 L323-324）；`_sharp_corners`（L173-192，approxPolyDP eps=2 于 L177，turn>=.5 跳过于 L182）；contour_path L472 无条件调用 collapse（属实）；L499 guard（`guard=endpoint_guard if raw_bulge>2. else 0`）；`_expanded_outer_mask` amount<=0 恒等（L689-690）；bridge 不传 protected_tips（L710）；mask_paths 生产调用 L721-728（endpoint_guard=5 于 L724，refine_err=None 分支 L726）；psd_import.py L417/L437 经 mask_paths 默认 bridge_notches=True 传导 endpoint_guard=5（L724）。pre_freeze_validation 各项数值断言与产物一致：FEATURE 全族触发且 removed=W-1、两 apex 在塌缩前 sharp corners、全链 M2=2.0px、WIDE/SHALLOW 不触发（all_conditions=false 的成因分别为宽度门 L422 与 flank 门 L479，判别力独立成立）、W=4 不触发/sharp_pre=7/adjacent=false、W=8/12 触发（8.062258/12.041595 留存）、slant30/45 不触发。父证据文件全部实存。

判定：B2 预注册**尚未达到可提交用户申请执行授权的状态**。errata closures 中 B2-P1-1/P1-3/P1-4 实质闭合，但 B2-P1-2 的关闭不完整（NEW-1，P1）：contour_path 内部角点级 collapse 通道（curve_fit.py:481，HEAD 默认 max_width=100）未被包装要求与自检覆盖，按现语料执行将使可采纳集按构造为空、导致假证伪。须先以 errata 闭合 NEW-1（建议同时闭合 NEW-2 的 precedence 声明），并按建议处置 NEW-3/NEW-4（P2，不阻断）。NEW-1 闭合并复核通过后，本预注册即满足「无未关闭 P0/P1」门槛，可申请执行授权。

独立 Critic（上下文隔离）签发 —— 判定：B2 预注册暂不可提交执行授权申请（存在未关闭 P1：NEW-1；NEW-2/3/4 为 P2）；闭合 NEW-1 后可提交

（self_sha256 由主会话按约定补算：对本行之前全部文件字节计算，去除末尾一个 CRLF）

---
主会话转录注记（2026-12-04）：本报告正文由 Critic 撰写、主会话逐字转录落盘。唯一编辑：§2 B2-P1-4 小节标题原输出含一处乱码伪影（「实////…////质」），已订正为「实质」，其余一字未改。

报告文件 hash（self_sha256，约定同 a0-threshold-freeze.json：对本行之前全部文件字节计算，去除末尾一个 CRLF）：e77b70d18bff78c53b86aa606e7a1013ee9a2d33812c84600d940e442f23143c

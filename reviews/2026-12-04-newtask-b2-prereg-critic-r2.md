# B2 预注册独立 Critic 报告 r2（errata-b2-2 闭合核验）

日期：2026-12-04

## §0 上下文隔离与形式声明

1. 本报告由一个与主会话上下文隔离的独立 Critic 会话作出；Critic 工具集仅为只读检索（search_file / search_content / read_file / lsp），无写文件与执行命令能力，未运行任何脚本、未计算任何哈希。
2. 分工声明：本报告正文由 Critic 撰写；物理落盘（reviews/2026-12-04-newtask-b2-prereg-critic-r2.md）与全部 sha256 补算由主会话完成。评审对象的 sha256 均由主会话提供（含 errata-b2-2 的 sha256=66bf9da64ed8f0630124f24d8f5175dd03f2f37c71717b8863b5ff0fcb9074f4），Critic 只读无法自算，仅核验了文件实存性与内容。
3. errata 自述不作为证据：凡 errata-b2-2 声称「已闭合 / 已改述 / 已声明」之处，Critic 一律对照冻结规格原文（prereg-spec-b2-v1.json，冻结 sha256=593c4177…）、errata-b2-1、r1 Critic 报告与业务源码（curve_fit.py）独立重验。

## §1 评审对象清单（sha256 由主会话提供，Critic 只读无法自算；实存性由 Critic 核验）

| # | 文件 | sha256（主会话提供） | 实存 / 通读 |
|---|---|---|---|
| 1 | reviews/2026-12-04-newtask-b2-prereg-critic.md（r1 报告） | e77b70d18bff78c53b86aa606e7a1013ee9a2d33812c84600d940e442f23143c | ✓（全文 132 行已通读，签名行与 errata-b2-2 source_review 引用一致） |
| 2 | output/tests/artifacts/data/newtask-b2/prereg-spec-b2-v1-errata-2.json | 66bf9da64ed8f0630124f24d8f5175dd03f2f37c71717b8863b5ff0fcb9074f4 | ✓（全文 35 行已通读） |
| 3 | output/tests/artifacts/data/newtask-b2/prereg-spec-b2-v1-errata-1.json | ac6a784888ffdbe5d32f345794a68f5f31dfba58a1b1a1979c94d0f7e1105787 | ✓（全文已通读，B2-P1-2/B2-P2-1 相关条目重验） |
| 4 | output/tests/artifacts/data/newtask-b2/prereg-spec-b2-v1.json | 593c4177656d5e2311cd87b04d11e0015eeeb9e7ff6b0c2be41e2e3014a96f63 | ✓（metrics L84-107、gates L108-112、admissibility L113-116、mechanism L46-50、prohibited L152-160 重验） |
| 5 | src/plugin-service/app/curve_fit.py | （未提供，非冻结产物） | ✓（L225-339、L440-529 直接读源复核） |
| 6 | output/tests/artifacts/data/newtask-b2/trigger-precheck.json | 3f5a41474257c68bbc5d7917bc9e4957bfdc285fb8f38f28b1a536b4cbf06efa | ✓（样本清单 / all_conditions / bridged_changed 全量检索复核） |
| 7 | output/tests/artifacts/data/newtask-b2/trigger-precheck-tip.json | f3123c3df8db3dec03d4240fab02beffbcf9aeb5e8e039a06617b0831e37666c | ✓（全文已通读） |
| 8 | output/tests/artifacts/scripts/_b2_diag_bridge.py | e38489f95aa48e5a28178db4903dc627928670d51bea5232a85b625da4f234b6 | ✓（全文已通读） |

## §2 B2-N1-1 闭合核验（NEW-1）

### 2.0 源码事实复核（errata-b2-2 closure 引述是否属实）

- curve_fit.py:481 `sharp=_collapse_narrow_inward_valleys(sharp,orientation,len(raw))` 属实；算子定义 L278-304（默认 `max_width=100.,min_flank=500.` 于 L278；inward 符号条件 L294；宽度门与双 flank 门 L295-296；合并为中点角点 `(p0+p1)/2` 于 L300）。errata-b2-2 closure 对该通道的描述与源码逐点一致。
- 全仓检索确认 collapse 类算子**仅有两处调用点**（L472、L481），均在 contour_path 内，无第三调用点（检索 `_collapse_narrow_inward_valleys|_collapse_narrow_valley_outline` 于 src/plugin-service/app 仅命中定义 L278/L307 与调用 L472/L481）——双算子包装范围完备。

### a) 双算子包装是否消除构造性空集通道 —— **成立**

- 技术可行性：contour_path 在 L472/L481 以模块全局名调用两算子（调用时解析），运行脚本以 `cf._collapse_narrow_inward_valleys` 模块属性替换（直接包装函数或 `functools.partial` 绑定 `max_width=2B`，L481 传三个位置实参、max_width 走默认值故可关键字绑定）技术上可同时生效。errata-b2-2 closure「两算子其余逐行不变」与假设的收紧维度一致（仅 max_width→2B，min_flank 维持 500）。
- 逻辑充分性：两算子的触发条件**完全同构**（L320-322 vs L294-296），且宽度量取同一 `_sharp_corners` 角对距离（raw 级 L310/L313-314 与 corner 级 L479/L481 同源）。因此对同一角对，两通道的触发判定不可能分歧：2B ≥ 角对距离时 raw 级先触发（L472 在 L481 之前）、角对随之消失、corner 级不再见到该对；2B < 角对距离时两通道皆不触发。预检实测 W=20 角对 short_px=19.026298（trigger-precheck.json L33），FEATURE 全族 all_conditions=true（L39/L96/L153/L210/L267）——即 NEW-1 的触发证据链属实；候选 B<10 下 2B≤18 < 19.026 → FEATURE 全族两通道构造性不触发 → apex 对作为相邻两独立角点存活 → M1/M2 不再构造性失败。**NEW-1 的构造性空集通道被消除。**

### b) 角点级自检能否真正拦截 / 口径是否语义清晰 —— **成立**

- 自检语义（errata-b2-2 verification_requirement）：逐 FEATURE 样本在候选 B<10 下断言 corner_level collapse_triggered=false，任一触发 → invalid run（与 G1 同级），不得据此判证伪。方向正确：既拦截包装失效导致的假证伪，也防止把包装失效误判为假设被证伪。
- 口径清晰性：因 raw 级与 corner 级条件同构且同源角对，在 B<10 FEATURE 上 raw 级构造性不触发（2B≤18 < W=20..100 的角对距离）→ corner 集合无「raw 级触发改变角点集合」的口径歧义；TIP 样本本就该触发（M3），自检明确只作用于 FEATURE，不与 M3 冲突。`corner_level=true ∧ raw_level=false` 在 B<10 FEATURE 上是「包装未生效」的近乎充要探针——自检有效。
- 边界说明：B=10（在 grid 内）不在断言范围。此时 W=20 角对 19.026 < 2B=20 → raw 级触发 → M1 构造性失败 → B=10 不可采纳，与 spec L115 expected_structure 的上界（B<10）一致，属假设预测的失败而非机制未行使，不应判 invalid——errata 未明写这一点，但断言明示 B<10 作用域、G1（spec L109）仅限 HEAD 级，字面合读可消解（记入 §4 R2-2 说明项，非漏洞）。

### c) 判定表新增字段是否足以供复核 —— **成立（附一处字段名不一致，见 R2-1）**

- raw_level / corner_level 两条 collapse_triggered + internal_effective_max_width（=2B）：复核者可由「corner_level=false ∧ raw_level=false（B<10 FEATURE）」确认候选确实生效于两通道，由「corner_level=true」定位包装失效。字段充分。
- 不一致：errata-b2-1 L18 要求落盘 `internal_collapse_effective_max_width`，errata-b2-2 L16 写作 `internal_effective_max_width`——同义异名（见 R2-1）。

### d) scope_note 是否引入假设漂移 —— **无实质漂移（扩展已显式披露）**

- 假设可证伪内容（spec L42：存在 B 使特征平段不删、伪影平段仍合并、A1/A2/A3 保持）与全部判据（M1-M4 定义与阈值 spec L84-106、G1/V3 spec L108-112）均未变——scope_note 声明属实。
- 双算子扩展确属对 spec L38/L42/L47（原文仅命名 `_collapse_narrow_valley_outline`）的**作用域扩展**：假设陈述「collapse 触发条件收紧为 |p1-p0|<=2B」的语义本就覆盖生产路径上同构的两处实例，且若不扩展，NEW-1 伪影将使预测不可检验（扩展是使假设可判定的必要条件，非改判据）。该扩展经 scope_note 显式披露并以 precedence_declaration 纳入生效修订（DEV-1 版本化 errata 先例），属透明修订，非隐藏漂移。
- 附带核验：扩展不破坏其余门——M4 对照（WIDE W=140 角对 ≈139 > 2B≤20；SHALLOW flank 400<500）两通道均不触发；TIP 在 B≥6 由 raw 级触发（W=12 角对 ≈11.045<12，W=8 角对 ≈7.07<8，与 trigger-precheck-tip.json removed=11/7 一致，L75/L50）、raw 触发后塌缩轮廓中点角与相邻角相距 600px（wall_length），corner 级无重复合并，M3 路径与「真值=平段中点」语义不变。

## §3 P2 处置核验（B2-N2-1 / N3-1 / N4-1）

| id | 核验 | 判定 |
|---|---|---|
| B2-N2-1（closes NEW-2） | precedence_declaration（errata-b2-2 L7-10）包含 r1 建议的全部要素：errata closures/amended_rules/p2_dispositions 构成对 target_spec 对应章节的生效修订；执行与验收基线显式冻结为「spec + errata-b2-1 + errata-b2-2 合读」；冲突以 errata 为准；并声明不修改冻结规格原文（沿用 DEV-1 先例）。run_script_must 复发通道被合读基线显式堵住 | **CONFIRMED**（附 R2-1：两 errata 之间的冲突排序未显式声明） |
| B2-N3-1（closes NEW-3） | 改述文本（errata-b2-2 L23）与 r1 §4 建议逐点一致。独立复核全部属实：trigger-precheck.json 无 CTRL_V_apex 样本（检索 CTRL_V_apex 于 data 目录仅命中规格/errata/脚本，预检 JSON 零命中）；全部 10 个样本 bridged_changed=false（L12/69/126/183/240/297/346/395/452/509，含 CTRL_POINT_V L507-509）；_b2_diag_bridge.py L20-24 确为 print（L20/L23/L24），输出仅进控制台、无 JSON 落盘；261px/bbox 不可复核的表述如实；「成立条件差异未定」与 r1 §4 第 4 项（CTRL_POINT_V 几何应同 mask 而结果相反）一致。registrations DEV-B2-1-evidence-correction（L26-31）登记本体不变、仅更正 evidence | **CONFIRMED** |
| B2-N4-1（closes NEW-4） | spec L111 V3 明文对 A1/A2/A3 给出回归门豁免（「A1/A2/A3 若对 B 不变，只能作为回归门…不得作为选择依据」）；M4 是设计上的常量门（spec L102-104），处置将其与回归门同类豁免，逻辑与 V3 原文豁免理由同构。M3 无需豁免（在 grid 上 B<6 为 false、B≥6 为 true，本就产生 ≥2 个取值）——豁免范围恰当、未过度 | **CONFIRMED** |

## §4 新发现

### R2-1 判定表字段名在 errata-b2-1 与 errata-b2-2 之间不一致，且 precedence_declaration 未声明两 errata 之间的冲突排序

- 严重级：P2（低危，不阻断）
- 证据：errata-b2-1 L18 要求落盘 `internal_collapse_effective_max_width`（=2B）；errata-b2-2 L16 要求落盘 `internal_effective_max_width`（=2B）。precedence_declaration（errata-b2-2 L8）只规定「冻结规格原文与 errata 冲突处以 errata 为准」，未规定 errata-b2-2 与 errata-b2-1 字面冲突时以何者为准。
- 影响：实现者可能落两个同义异名字段或无所适从；合读语境下 errata-b2-2 明写「B2-P1-2 的包装闭包**扩展**为双算子」可自然消解（后者为细化），故不构成 P1。
- 处置建议：执行脚本判定表统一采用一个字段名（或在判定表元数据注明「internal_effective_max_width 即 errata-b2-1 所称 internal_collapse_effective_max_width」）；或后续 errata 补一句「errata 编号较大者对字面冲突为准」。

### R2-2 说明项（非漏洞）：B=10 上 FEATURE 触发属假设预测失败，未被显式声明

- 严重级：P2（信息性）
- 证据：errata-b2-2 verification_requirement 将 corner_level 断言限定「候选 B<10」，但未明写「B=10 上 W=20 的 raw_level collapse_triggered=true 属 expected_structure 上界（spec L115）内的假设预测失败，经 M1 判不可采纳，不得判 invalid run」。按 spec L109（G1 仅 HEAD 级）与 L164（G1 失败才 invalid）字面合读已可消解。
- 处置建议：执行脚本判定表对 B=10 的 W=20 样本如实记录 raw_level=true 并在 verdict 叙述中注明走 M1 通道即可；无须新 errata。

### 其余对抗性检查未构成新发现

- 第三删除通道排查：`_drop_short_corner_folds` 非强制分支要求 mouth<=15（curve_fit.py:264），FEATURE W=20..100 被排除，不构成 apex 角删除通道；`_drop_terminal_corner_stubs`（L328 起）作用于段级（max_length=15），不删 apex 角。collapse 类算子经全仓检索确认仅 L472/L481 两处调用，双算子包装范围完备。
- G1-FEATURE 与 M2 HEAD 基线不受双算子扩展影响：HEAD 下 L472 先触发（FEATURE 角对 ≤100 ≤ max_width=100）→ apex 对在 L481 之前已消失；预检 M2=2.0px（trigger-precheck.json L48 等）系全链实测（contour_path 本就包含 L481），基线为测量值而非假设值；G1-FEATURE 断言（removed=W-1、塌缩前角点成员）仅涉 raw 级（trigger-precheck.json L41-42），与 corner 级无耦合。
- M3 口径：M3 的「removed>0」（spec L98）字面指 raw 级删点；因两通道条件同构，不存在「corner 级触发而 raw 级不触发」的分歧场景，M3 无需改述；B=6 边际（W=12 角对 ≈11.045，余量 0.955px<1px）已由 errata-b2-1 B2-P2-1 处置（落盘 short_px、失败回用户裁决、不得直接宣称证伪）。附：11.045 口头值与留存产物自洽（W=20 角对 19.026298=sqrt(19²+1²)，同构推 W=12 → sqrt(11²+1²)=11.045）。
- errata-b2-2 的 no_rerun_declaration（L33）与 spec prohibited L153、errata-b2-1 L51 一致；git 6cab598 零 diff 无法以只读工具核验，按声明采信并留待执行授权阶段复核。
- errata-b2-2 对 r1 报告的引用（L6）与 r1 签名行逐字一致。

## §5 结论

errata-b2-2 对 NEW-1 的闭合（B2-N1-1）经源码与预检产物独立复核**充分**：双算子包装在技术上可同时生效、覆盖 contour_path 全部两处 collapse 调用点，构造性空集通道被消除；角点级自检是包装失效的有效探针且口径清晰；判定表字段足以复核；scope_note 无隐藏假设漂移。NEW-2/3/4 的 P2 处置均与 r1 建议一致并经独立证据核验闭合。errata-b2-2 自身仅引入两个 P2 级低危/信息性事项（R2-1 字段名不一致、R2-2 B=10 说明项），均不阻断，可用一句执行注记消解。

判定：B2 预注册**已达到可提交用户申请执行授权的状态**（无未关闭 P0/P1；R2-1/R2-2 为 P2 级随执行注记处理即可）。

独立 Critic（上下文隔离）签发 —— 判定：errata-b2-2 充分闭合 NEW-1 并处置 NEW-2/3/4，无未关闭 P0/P1，B2 预注册可提交执行授权申请

（self_sha256 由主会话按约定补算）

---
主会话转录注记（2026-12-04）：本报告正文由 Critic 撰写、主会话逐字转录落盘，一字未改。

报告文件 hash（self_sha256，约定同 a0-threshold-freeze.json：对本行之前全部文件字节计算，去除末尾一个 CRLF）：8eaefa5d45e77c9049e4af7e2c9f227d01edf1feb7c86bdcd7f0031c0963a887

# B2 errata-b2-3 独立 Critic 复审报告

日期：2026-12-04

## §0 形式声明

- 本报告由上下文隔离的独立 Critic（errata-b2-3 复审轮、攻击者角色）撰写，全程仅使用只读工具（search_file / search_content / read_file）核验，未写任何文件、未执行任何命令、未计算任何哈希。
- 评审对象清单中各项的 sha256 均由主会话提供，本 Critic 无能力自算哈希；实存性（文件存在于所述路径、内容与引用行号相符）由本 Critic 逐项核验。
- 本报告正文由 Critic 撰写，物理落盘（reviews/2026-12-04-newtask-b2-errata3-critic.md）与本文件的 self_sha256 补算由主会话按约定执行。

## §1 评审对象清单

| # | 文件 | sha256（主会话提供） | 实存性 |
|---|---|---|---|
| 1 | e:\Nine_Cats\tailoring-clothes-plugin-v2\output\tests\artifacts\data\newtask-b2\prereg-spec-b2-v1-errata-3.json | 8977d0d1948dc56b50b4a67b08dfb18d75817c1ee7b343d26488d6f75afbe360（主会话提供，本 Critic 只读核验实存性与行号内容） | 已核验（52 行，L2-L51 内容与下文引用一致） |
| 2 | e:\Nine_Cats\tailoring-clothes-plugin-v2\output\tests\artifacts\data\newtask-b2\prereg-spec-b2-v1.json | 593c4177656d5e2311cd87b04d11e0015eeeb9e7ff6b0c2be41e2e3014a96f63（冻结；与判定表 L6 交叉一致） | 已核验（L106/L111/L114/L148 逐字比对） |
| 3 | e:\Nine_Cats\tailoring-clothes-plugin-v2\output\tests\artifacts\data\newtask-b2\prereg-spec-b2-v1-errata-1.json | ac6a784888ff…05787（冻结；全值见判定表 L7） | 已核验 |
| 4 | e:\Nine_Cats\tailoring-clothes-plugin-v2\output\tests\artifacts\data\newtask-b2\prereg-spec-b2-v1-errata-2.json | 66bf9da64ed8…074f4（冻结；全值见判定表 L8） | 已核验 |
| 5 | e:\Nine_Cats\tailoring-clothes-plugin-v2\reviews\2026-12-04-newtask-b2-exec-critic.md | 97c4c6f7f9152439f89a7bcbf52123b07543252c9da615f46a4c1c6e9226493d | 已核验（L127 为其 self_sha256 登记） |
| 6 | e:\Nine_Cats\tailoring-clothes-plugin-v2\output\tests\artifacts\data\newtask-b2\b2-threshold-scan.json | 未提供（运行后产物） | 已核验（key 行号引用均成立） |
| 7 | e:\Nine_Cats\tailoring-clothes-plugin-v2\output\tests\artifacts\data\newtask-b1\synthetic-threshold-scan-errata1.json | 未提供（B1 冻结产物，E4 先验） | 已核验（L62-130、L1410-1412） |
| 8 | e:\Nine_Cats\tailoring-clothes-plugin-v2\src\plugin-service\app\curve_fit.py | 非冻结 | 已核验（L20-33 / L182 域 / L307-325 / L463-529） |

## §2 用户条款四逐项判定

### §2.1 A2 修订口径的推导性核验（E1–E5 逐条）

**E1（spec L148 域归属声明）——逐字成立。** 冻结规格 L148：「_smooth_open(radius=9) 对塌缩跳变的放大（B0 确认的 12.39px 侧壁偏差）——属平滑算子域，由回归 A3 与执行阶段真实验收覆盖，非 B2 判据」。errata-3 L9（mechanical_evidence E1）引文与规格原文逐字相符。

**E2（L114 把 A1/A2/A3 列为合取）——逐字成立。** 冻结规格 L114：「B 可采纳 ⇔ M3 全 true ∧ M4 全 true ∧ M1 全部 <=1.5 ∧ M2 全部 <=1.5 ∧ A1 <=1.0 ∧ A2 <=1.5 ∧ A3 <=1.0（全部 FEATURE/TIP/回归样本）」。errata-3 L10 引文逐字相符。

**E3（L111 与 L114 冲突，主会话登记）——逐字成立，且确为执行 Critic 未检出。** 冻结规格 L111（V3_discriminative 末句）：「A1/A2/A3 若对 B 不变，只能作为回归门（须全通过），不得作为选择依据」。errata-3 L11 引文与该句逐字相符。攻击性复核：执行 Critic 报告全文（reviews/2026-12-04-newtask-b2-exec-critic.md）确实未引用 L111——其 §4.5（L89）只建立了「L148 vs L114」冲突，L111 这条规格文本内部直接禁止 L114 用法的更强依据未被其引用。主会话「执行 Critic 未指出、由本会话登记」的声明属实。E3 确为更强机械依据：无须借助 L148 的域归属声明，规格自身已禁止该用法。

**E4（B1 冻结先验）——数值成立。** B1 synthetic-threshold-scan-errata1.json baseline 行（bound=null，L62-63）S_CORNER 各样本 corner_apex_anchor_px（L94/L100/L106/L112/L118/L124/L130）= 2.000815 / 1.429697 / 2.116774 / 3.214534 / 3.572677 / 5.933069 / 5.473941，与 errata-3 L12（E4）所引 7 值逐一相同；B1 L1410 admissible_bounds=[]、L1412 verdict=HYPOTHESIS_FALSIFIED，与 E4 的「A2 在 B1 中从未通过」陈述一致。该产物冻结于 B2 执行之前 → 先验性成立。

**E5（本次运行恒定失效仅作显形证据）——事实成立但措辞有一处歧义（见 R3-5）。** 判定表核验：A2 数值在 B=0.5 行（L506/519/532/545/558/571/584）与 B=10 行（L3047/3060/3073/3086/3099/3112/3125）**逐位相同**（2.000815/1.429695/2.116776/3.214533/3.572677/5.933067/5.473943），且与 B1 HEAD 基线差 ≤2e-6px；A1/A3 同样逐位恒定（§2.3 表）。A2 门布尔在全部 8 个 B 下均 false（L628、991、1354、1717、2080、2443、2806、3169）。

**推导链闭合性。** 闭合链为：L114 把 A1/A2/A3 列为合取（E2）→ L111 禁止对 B 不变的度量作选择依据（E3）→ A1/A2/A3 对 B 不变（结构性事实，三重独立依据：(a) 冻结规格 L81 自己预注册「collapse 在这三族上不触发……A1/A2/A3 预期对 B 不变」；(b) 判定表 G0 全部 8 B × 全部回归样本 raw/corner triggered=false，如 L499/501 ↔ L3040/3042；(c) E4 先验证明 A2 失效为 HEAD 固有）→ 按 L111 字面移出合取、降级回归门。**反事实检验（posthoc_isolation 攻击）通过**：仅凭 E4（B1 冻结产物）+ 规格 L81/L111/L114/L148，在 B2 执行前即可推出同一缺陷与同一修订——本次运行数值未参与任何口径确定。旁证：修订后结果（可采纳 {6.0}）与预注册 expected_structure（spec L115「预期可采纳 B ⊆ {6.0}」）一致，即修订是**预测性的**而非拟合性的。

**结论 §2.1：修订口径由规格条款推导，不由本次数据反推；E1-E5 全部成立，推导链闭合。**

### §2.2 L111 与 L114 冲突的处置

**处置正确。** (a) A2 移出 per_B_rule 合取、降级为回归门 = L111 字面的直接执行（errata-3 B2-R3-1 closure，L20）；L111 明文「不得作为选择依据」，而 L114 将其列为合取即选择依据——冲突只能以牺牲 L114 的 A1/A2/A3 子句消解，别无二解（若保留 L114 字面则 L111 的禁令被架空，若按 L111 则该门在 HEAD 下「须全通过」永不可满足，见 §2.5）。(b) precedence 已被显式管理：errata-3 L46-49 声明最新 errata 优先，取代 errata-b2-2 的三件合读——被取代的文本包括 errata-b2-1 B2-P1-1 amended_rule（errata-1 L13，其中仍含 A1≤1.0∧A2≤1.5∧A3≤1.0），冲突消除路径完整。(c) 未把冲突处置滑向阈值放宽：A1/A3≤1.0、A2≤1.5 的绝对阈值「原样保留为回归记录参照，逐 B 落盘，不得删除」（B2-R3-3 closure，errata-3 L34），核验确认修订后 per_B_rule 文本（errata-3 L27）不含任何阈值改动。

### §2.3 逐度量错配排查表（M1/M2/M3/M4/A1/A2/A3 全列）

判定标准（从 L111/L114 结构提取）：一个度量合法参与「选择依据」，当且仅当其度量对象位于候选算子（collapse，max_width=2B）的响应域内，且 grid 覆盖其响应边界——等价操作化即 V3 的 (grid×样本) ≥2 distinct 判据（L111 首句）。

| 度量 | 度量对象域 | 逐 B 取值（判定表证据） | 对 B 响应？ | errata-3 处置 | 本 Critic 判定 |
|---|---|---|---|---|---|
| M1（FEATURE apex 角点普查） | **collapse 域**：HEAD 下 FEATURE 全族触发、removed=W−1（L32/51/70/89/108），B=10 raw 触发（L3202） | B=0.5–6.0 全 1.0（L625/988/1351/1714/2077/2440/2803）；B=10 → 20.024984（L3166）= HEAD 基线 M1_head_max_px（L47）逐位同 | **是**（grid 内实现，V3 2 distinct，L3185-3188） | 保留合取 | 正确 |
| M2（FEATURE apex 最终锚点） | **collapse 域**（经 contour_path 全链） | 1.0 ×7（L626…2804）；B=10 → 2.0（L3167）= HEAD 2.0（L44-48） | **是**（2 distinct，L3189-3192） | 保留合取 | 正确 |
| M3（TIP 触发布尔） | collapse 域 | false ×6（B≤4.0，L623…2438）；true（6.0/10.0，L2801/3164） | **是**（下界判别力） | 保留 | 正确 |
| M4（对照不触发布尔） | collapse 域，但 WIDE(140)/SHALLOW(墙400) 在全部 grid B 下均超触发域 | 8×true 恒定（L624/987/1350/1713/2076/2439/2802/3165） | 否（但**失败方向有定义**：候选若致对照触发即翻 false） | 豁免 V3（errata-b2-2 B2-N4-1，冻结在先） | 正确（恒 true 不会制造假证伪或假可采纳；与 A2 的恒 false 制造假证伪有本质方向差异） |
| A1（S_EDGE 锚点-多边形距离） | smooth 域（collapse 全 B 不触发，G0；数值由 _smooth_open L508 链产生） | 0.447554/0.222438/0.256168/0.0（B=0.5 行 L457/469/481/493 ↔ B=10 行 L2998/3010/3022/3034 逐位同）；8×true（L627…3168） | 否 | 降级回归门 | 正确（且**结果中性**：原合取下全过，移除不改变可采纳集） |
| A2（S_CORNER corner_apex_anchor_px） | **smooth 域**：_smooth_open(radius=9)（curve_fit.py L508，refine_err=None 分支）19 点滑动均值（L26-27）仅显式保护 span 端点（L28、L509），span 内部 apex 被拖离 | 7 样本 ×8 B 逐位恒定（§2.1 E5）＝B1 HEAD（≤2e-6）；8×false（L628…3169） | **否——结构性恒定** | **降级回归门（P1 正主）** | 正确 |
| A3（S_ARC） | smooth 域（同 A1） | 0.246594/0.201962/0.306133（B=0.5 L596/608/620 ↔ B=10 L3137/3149/3161 逐位同）；8×true（L638…3179） | 否 | 降级回归门 | 正确（结果中性） |

**对「M1/M2 在 B<10 侧恒定是否同类错配」的攻击性裁定：不算同类错配。** 理由三条：

1. **结构域差异真实存在，非叙述性区分。** M1/M2 的度量对象（FEATURE 族 apex）位于候选算子的触发域内——存在 grid 内的 B 使改变 B 改变度量：W=20 塌缩前角对距离 19.026298px（trigger-precheck.json short_px，经执行 Critic §3.1 核验），触发条件 19.026298 ≤ 2B 在 B=10（2B=20）成立并在运行中实际发生（L3202 R2_2_declaration：raw_level_collapse_triggered=true、removed=19；M1 跳至 20.024984）。而 A1/A2/A3 的度量对象在**任何 B**（不止 grid 内）下 collapse 均不触发（无满足条件的相邻角点对，spec L77-81 预注册即明示），其取值由与候选完全无关的 _smooth_open 域产生。「对 B 不变」在 L111 语境下是「在 grid 上无响应」，M1/M2 有响应且响应落在 grid 内。
2. **V3 的 ≥2 distinct 判据足以豁免，且不是唯一保险。** L111 把「对 B 不变」操作化为 (grid×样本) ≥2 distinct；M1∈{1.0, 20.024984}、M2∈{1.0, 2.0}（L3185-3192）均通过。此外预注册 expected_structure（L115）独立预测「M1/M2 给出上界（W=20 ⇒ B<10）」——运行结果精确命中该预测，M1/M2 的判别角色是预注册设计的一部分而非事后安排。
3. **失效方向不对称。** A2 的恒定为 false（HEAD 固有失效）→ 制造构造性空集 → 假证伪；M1/M2 在 B<10 的恒定值为 **pass**，恒 pass 不排除任何 B、不制造任何账目失真；其在 B=10 的失效是候选算子真实作用的如实反映（不是失明，是「看到了预期的坏事」）。

**对「M1/M2 度量对象与 A1/A2/A3 是否真有域差异」的裁定：有。** M1/M2 对象 = 塌缩后 raw / 最终锚点上的 FEATURE apex，其数值由「collapse 是否删平段」决定（HEAD 20.02px vs 候选 1.0px，比值 20 倍）；A1/A2/A3 对象 = 回归族最终锚点，其数值由 smooth/拟合链决定，collapse 两通道全程零触发（每样本 raw_level/corner_level triggered=false 全 8 B 成立）。B2-R3-2 closure（errata-3 L26-28）对该差异的表述（「collapse 在回归族零触发（G0 断言）时全链与 HEAD 逐位相同」）与判定表证据相符。

**对 errata-3 的 B2-R3-2（A1/A3 一并降级）与 M1/M2 保留论证的裁定：均正确。** A1/A3 降级为一致性措施且结果中性；M1/M2 保留论证引用的 B=10 M1 响应真实存在（但见 R3-6 的引证出处瑕疵）；M3/M4 豁免援引 errata-b2-2 B2-N4-1（errata-2 L24）准确——该豁免冻结于执行前，非本次新增。**无第五个同类错配度量**：修订后 per_B_rule 的全部成员（M3/M4/M1/M2）与降级成员（A1/A2/A3）已穷尽规格定义的全部 admissibility 度量；G0/G1/V3/角点级自检为 run 有效性门（invalid run 通道），不在「选择依据」范畴，L111 亦未将其纳入 V3 约束对象。

### §2.4 smooth 域机制问题的保留（B2-R3-4）

**保留充分，「顺手注销」通道被堵死。** 逐项核验：

1. errata-3 L42（B2-R3-4 closure）显式声明：不掩盖、不注销、不结案；属 B0 已确认的独立平滑域机制；修复须另行立项，状态不随 B2 结案或通过而改变。
2. **可核查的持续监控未被拆除**：B2-R3-3 closure（L34）明令 A1/A2/A3 绝对阈值「原样保留为回归记录参照，逐 B 落盘，不得删除」；rerun_prerequisites（L50）要求重跑时「A1/A2/A3 逐 B 落盘并附 HEAD 对照」。即 S_CORNER apex 偏差（2.00–5.93px）在每次重跑中继续留痕，任何后续会话都能看到该机制仍在失效——不存在「数据消失导致机制被遗忘」的通道。
3. 域归属与 L148 一致：smooth 偏差「非 B2 判据」是冻结规格自身的声明（L148），B2-R3-4 只是把执行层的口径对齐到规格，未缩小任何机制的账面范围。

唯一建议级缺口：B2-R3-4 未给该独立工作项分配登记编号（如仿 errata-1 DEV-B2-1 的 registrations 体例），承接依赖叙述层声明。不构成 P0/P1（见 R3-7 的相关引证问题）。

### §2.5 修订后 per_B_rule 的区分力与回归门语义

**V3 取值多样性未被修订破坏。** 修订只改变「哪些度量参与合取」，不触碰任何度量的定义、阈值或取值集合：M1/M2/M3 的 (grid×样本) 取值集合（L3183-3196）与运行前完全相同，pass=true（L3198）；M4/A 门豁免沿用 errata-b2-2 B2-N4-1（冻结在先）。修订后用于选择的度量 M1/M2/M3 恰为全部通过 V3 的度量——V3 约束与选择集完全对齐，无「恒定度量残留在选择集内」的残余错配。

**判定力核验：修订后规则仍给出唯一可采纳 B ⊆ {6.0}。** 逐门推导：
- M3 下界：W=12 塌缩前角对 11.045361px ≤ 2B ⇒ B ≥ 5.52 ⇒ grid 内仅 {6.0, 10.0} 通过（运行实证：false 至 B=4.0，true 自 B=6.0，L623…2801）。
- M1/M2 上界：W=20 的 19.026298 ≤ 2B ⇒ B ≥ 9.51 ⇒ B=10 触发并失败（M1=20.024984>1.5，L3166），B≤6.0 全过（1.0/1.0，L2803-2804）。
- M4：恒 true，无约束。
- 合取 ⇒ 唯一可采纳 {6.0}，与预注册 expected_structure（spec L115）逐字吻合。
- **反事实攻击**：若 M1/M2 被错降级，M3 单独将放过 B=10（W=20 特征平段被删）⇒ B*=10 为错误选择。M1/M2 必须留在合取内——errata-3 保留它们是必要且正确的，其保留论证（collapse 域有响应）经 §2.3 攻击成立。

**「候选相对 HEAD 不恶化」回归门语义（B2-R3-3）的漏洞攻击——未发现 P1 级漏洞。**

1. **invalid run 与证伪判据混淆？** 机制上不可达：候选使回归指标劣化要求 collapse 在回归样本上产生作用，而 G0-REGRESSION（errata-1 B2-P2-2）已把「回归样本任一通道触发」先行判 invalid run；collapse 不触发 ⇒ 输出链与 HEAD 逐位相同 ⇒ Δ=0。「不恶化」门实际是 G0 之外近乎空转的双保险。即便伪触发，处置为 invalid run + 记 errata + 重跑（errata-3 L34），方向保守——不可能由此产生假 SUPPORT 或假证伪。与 spec L164「G1 门失败 → invalid run → 重跑并记 errata」同级处置一致。
2. **「须全通过」的重释是否合法？** L111 的字面「须全通过」若按绝对阈值执行，则任何运行（含 HEAD 自身，E4）都过不了 A2 门 ⇒ B2 永久不可执行，与 L148「smooth 域非 B2 判据」直接矛盾——「不恶化」是唯一自洽读法。该重释由 L111+L148 合读推导（errata-3 L35），未引用本次运行数值，post-hoc 隔离声明成立。
3. **噪声容差 2e-6px 是否合理？** 经验依据充分：B1 HEAD 与 B2 行的同名值最大偏差恰为 2e-6（1.429697↔1.429695、2.116774↔2.116776、3.214534↔3.214533、5.933069↔5.933067、5.473941↔5.473943）。容差=观测最大偏差、零余量：超差将伪触发 invalid run，但处置路径（errata、不判证伪）已预先指定，风险方向保守（见 R3-8 的备忘）。
4. **阈值未放宽**：1.5/1.0 逐字保留为记录参照；M1/M2 的 1.5px 仍是合取绝对门。核验无误。

## §3 新发现

### R3-5（P2）：E5 括注措辞歧义——易被误读为「A1/A2/A3 在 B=10 有变化」

- **证据**：errata-3 L13（E5）：「A1/A2/A3 数值在全部 8 个 B 下逐位恒定（除 B=10 的 FEATURE 相关度量外）」。事实核验：A1/A2/A3 在**全部 8 个 B（含 B=10）**下逐位恒定（§2.1/§2.3 证据）；B=10 发生变化的是 M1/M2（FEATURE 度量），不在 A1/A2/A3 之列。
- **影响**：按字面可误读为 A1/A2/A3 的恒定性在 B=10 存在例外，削弱 E5 的精确性；不影响 E5 的实质主张与修订有效性。
- **处置建议**：无需改冻结文件；在重跑授权申请与重跑判定表说明层澄清：「A1/A2/A3 恒定性无 B=10 例外；B=10 变化的是 M1/M2」。

### R3-6（P2）：B2-R3-2 的引证出处失实——「（B1/B2 双产物一致）」在 B1 冻结产物中不存在

- **证据**：errata-3 L27：「B=10 的 W=20 上 M1=20.024984px 的响应（B1/B2 双产物一致）」。核验：B1 synthetic-threshold-scan-errata1.json 为 smooth 算子任务产物，全文无 FEATURE 族 / M1_apex_corner_census 字段（baseline 行 L62-139 只有 S_EDGE/S_CORNER/S_ARC）；20.024984 的真实双证据在 **B2 判定表内部**：HEAD 基线 M1_head_max_px=20.024984（L47）与 B=10 行 M1_feature_max_px=20.024984（L3166）逐位一致。
- **影响**：与 errata-b2-1 B2-P1-3 已处置过的「引用失实（虚假出处声明）」同类（该先例定级 P1，但彼处引用支撑阈值、此处仅作佐证引注，且正确证据更强更近）。不动摇 B2-R3-2 的结论。
- **处置建议**：重跑前的说明层（或下一 errata 的账目更正，仿 errata-2 DEV-B2-1-evidence-correction 体例）将该括注更正为「（B2 判定表内 HEAD 基线 L47 与 B=10 行 L3166 逐位一致）」。

### R3-7（P2）：errata-3 对 spec L148 的逐字引用与冻结 errata-b2-1 B2-P2-5 的在先改述未 reconcile

- **证据**：errata-3 L9（E1）与 L42（B2-R3-4）均引用 L148 原文「由回归 A3 与执行阶段真实验收覆盖」；而 errata-b2-1 B2-P2-5（errata-1 L38）已裁定「『radius-9 放大由回归 A3 覆盖』**不准确**」，并将 scope_exclusions 对应条目改述为「由 collapse 修复消除成因 + 执行阶段真实导出级验收覆盖」。且 B2-P2-5 所写「scope_exclusions **第 3 条**」与被引文本实际所在的**第 2 条**（L148，1 起数：L147=bridge、L148=smooth、L149=arc）存在条目序号错位——从改述内容（「collapse 修复消除成因」）看指向的只能是 L148。
- **影响**：errata-3 的推导（B2-R3-3/B2-R3-4 引 L148）引用的是已被在先冻结 errata 宣布「不准确」的措辞，且未声明按修订后文本同等成立。**不影响实质结论**：L148 原文与 P2-5 改述版均支持「smooth 域非 B2 判据、机制保持开放」，errata-3 的 precedence_declaration（L46-49，最新优先）在字面层面亦可消解冲突；故定 P2 非 P1。
- **处置建议**：重跑授权申请时附一句账目澄清：B2-R3-3/B2-R3-4 的推导在 P2-5 改述后的 L148 文本下同等成立（改述版仍为「非 B2 判据 + 另行覆盖」语义）；顺带更正 errata-b2-1 B2-P2-5 的条目序号为「第 2 条」。本项属 errata-b2-1 的在先瑕疵复发于引用层，非 errata-3 新造。

### R3-8（P2，备忘级）：B2-R3-3 的两处执行歧义与容差零余量

- **证据/影响**：(a) errata-3 L34「仅当候选使**某回归指标**劣于 HEAD」未明确逐样本还是族聚合口径（保守读法 = 任一样本 Δ>容差即门失败，建议重跑规格显式化）。(b) 容差 2e-6px 与已观测跨运行最大偏差（≤2e-6，§2.5.3）零余量：未来运行偏差若达 3e-6 将伪触发 invalid run；处置路径（errata、不判证伪）已指定，方向保守，可接受。(c) rerun_prerequisites（L50）要求「附 HEAD 对照」，但未显式要求 HEAD 基线在重跑同次运行内重测（若复用 b2-threshold-scan.json 旧值，2e-6 容差恰好覆盖跨运行噪声，两读法均可运行）。
- **处置建议**：重跑规格（或重跑脚本注释）中显式化三点：逐样本口径、HEAD 基线同次重测、超差即 invalid run 走 errata。

另两处纯形式注记（不列级）：errata-3 L4 status 字段「CALiber」大小写笔误；B2-R3-2 修订后 per_B_rule 括注「（FEATURE/TIP 样本）」沿袭原 L114 括注风格但 M1/M2 实仅定义于 FEATURE 族（errata-1 B2-P1-1 已逐族显式化，可径引）。

## §4 结论

1. **errata-b2-3 闭合执行 Critic 的 P1**：A2 判据域错配的修正由规格内部条款（L111 主依据 + L114 冲突文本 + L148 域归属 + L81 预注册预期）与 B1 冻结先验（E4）推导，posthoc_isolation 的反事实检验通过；E1-E5 全部成立，E3 与 L111 逐字相符且确为执行 Critic 未检出的更强依据；逐度量排查（7 个度量全列）确认无残余同类错配，M1/M2 保留与 A1/A3 降级的论证均经攻击成立；smooth 机制被保留而非掩盖；修订后 per_B_rule 仍给出唯一可采纳 B={6.0}，与预注册 expected_structure 一致，回归门「不恶化」语义无 P1 级判定漏洞。
2. **无未关闭 P0/P1**。新增发现 R3-5/R3-6/R3-7/R3-8 均为 P2（措辞歧义、引证出处、在先 errata 的引用层 reconcile、执行歧义备忘），不阻断，均有说明层或账目更正级处置建议。
3. **B2 达到可申请同一 grid 重跑授权的状态**：建议主会话在申请重跑授权时附带上述四项 P2 的说明层处置（尤其 R3-6 的引证更正与 R3-8 的三点显式化），并维持 rerun_prerequisites（errata-3 L50）的全部约束不变。

独立 Critic（上下文隔离）签发 —— 判定：errata-b2-3 闭合执行 Critic P1，修订口径由规格条款与 B1 冻结先验推导、非本次数据反推，逐度量排查无残余错配、判定力与机制保留均成立，新增 4 项 P2 不阻断，B2 达到可申请同一 grid 重跑授权的状态（无未关闭 P0/P1）

（self_sha256 由主会话按约定补算）

报告文件 hash（self_sha256，约定同 a0-threshold-freeze.json：对本行之前全部文件字节计算，去除末尾一个 CRLF）：83fdd1218bca7885e4dae4afdced3ea89e4ed8c18b9e344d9df4ca8ab92df763

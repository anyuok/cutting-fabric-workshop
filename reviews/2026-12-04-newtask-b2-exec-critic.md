# B2 执行结果独立 Critic 报告

日期：2026-12-04

## §0 形式声明

- 本报告由上下文隔离的独立 Critic 撰写，仅使用只读工具（search_file / search_content / read_file）核验，未写任何文件、未执行任何命令、未计算任何哈希。
- 评审对象清单中各项的 sha256 均由主会话提供（并经 b2-run-freeze.json 与判定表 hashes 字段交叉比对一致）；本 Critic 无能力自算哈希，实存性（文件存在于所述路径、内容与引用行号相符）由本 Critic 核验。
- 本报告正文由 Critic 撰写，物理落盘（reviews/2026-12-04-newtask-b2-exec-critic.md）与本文件的 self_sha256 补算由主会话按约定执行。

## §1 评审对象清单

| # | 文件 | sha256（主会话提供，本 Critic 只读核验实存性） |
|---|---|---|
| 1 | e:\Nine_Cats\tailoring-clothes-plugin-v2\output\tests\artifacts\data\newtask-b2\b2-threshold-scan.json（3221 行，判定表） | 未提供（运行后产物，由 _b_artifact_hashes.py 事后登记） |
| 2 | e:\Nine_Cats\tailoring-clothes-plugin-v2\output\tests\artifacts\scripts\_b2_run_scan.py | faaa0a007e6a64322f5918e18ca14deef4fac985e85fc4e515f03a375326a359 |
| 3 | e:\Nine_Cats\tailoring-clothes-plugin-v2\output\tests\artifacts\data\newtask-b2\b2-run-freeze.json | 未提供 |
| 4 | e:\Nine_Cats\tailoring-clothes-plugin-v2\output\tests\artifacts\data\newtask-b2\prereg-spec-b2-v1.json | 593c4177…96f63（冻结） |
| 5 | e:\Nine_Cats\tailoring-clothes-plugin-v2\output\tests\artifacts\data\newtask-b2\prereg-spec-b2-v1-errata-1.json | ac6a7848…05787（冻结） |
| 6 | e:\Nine_Cats\tailoring-clothes-plugin-v2\output\tests\artifacts\data\newtask-b2\prereg-spec-b2-v1-errata-2.json | 66bf9da6…074f4（冻结） |
| 7 | e:\Nine_Cats\tailoring-clothes-plugin-v2\output\tests\artifacts\data\newtask-b1\synthetic-threshold-scan-errata1.json | 未提供（B1 已结案运行，对照用） |
| 8 | e:\Nine_Cats\tailoring-clothes-plugin-v2\src\plugin-service\app\curve_fit.py | 非冻结产物 |

另实存并核验的关联冻结预检产物：trigger-precheck.json（3f5a4147…6efa）、trigger-precheck-tip.json（f3123c3d…66cc）。

## §2 脚本对合读基线的符合性核验（逐条）

对照基准 = spec（冻结原文）+ errata-b2-1 + errata-b2-2 合读（errata-b2-2 precedence_declaration，errata-2 L7-10）。逐条核验 _b2_run_scan.py：

1. **双算子包装（errata-b2-2 B2-N1-1）**：`install_candidate(B)` 同时替换 `cf._collapse_narrow_valley_outline` 与 `cf._collapse_narrow_inward_valleys` 模块属性（脚本 L180-181、L200-201），使 `contour_path` 内部调用即候选算子——curve_fit.py L472（raw 级）与 L481（角点级）正是通过模块属性调用（`raw=_collapse_narrow_valley_outline(raw)`、`sharp=_collapse_narrow_inward_valleys(...)`），monkeypatch 生效路径成立。包装参数 max_width=2.0*B、min_flank=500.（脚本 L189、L195-196），与生产默认 min_flank=500.（curve_fit.py L307、L278）逐值一致，其余参数走原函数默认 → 「其余逐行不变」成立。未采用「先手工塌缩 + 原样 contour_path」，符合 errata-b2-1 B2-P1-2 禁令。
2. **判定表字段**：逐样本逐 B 落盘 `raw_level_collapse_triggered` / `corner_level_collapse_triggered`（脚本 L345-348）与统一字段名 `internal_effective_max_width`=2B（L344；字段名注记见判定表 L29 与 errata-b2-1 L18 / errata-b2-2 L16 的 R2-1 处置一致）。抽查 8 个 B 行字段齐全（如 B=0.5 行 L495-507、B=10 行 L3036-3047）。
3. **角点级自检（errata-b2-2 verification_requirement）**：FEATURE 且 B<10 时断言 corner_level 不触发，违反 → invalid_reasons（脚本 L392-400）；判定表 `corner_self_check_invalid_reasons: []`（L230）。
4. **R2-2 处置**：B=10 的 W=20 raw 触发走 M1 通道声明，不判 invalid（脚本 L443-448；判定表 R2_2_declaration L3201-3204），与 spec L115 expected_structure 上界（B<10）及 errata-b2-1 无冲突。
5. **M4 与 A1/A2/A3 的 V3 豁免**：脚本 L437-441 仅对 M1/M2/M3 要求 ≥2 个不同取值，豁免注记照抄 errata-b2-2 B2-N4-1（判定表 L3199）。
6. **HEAD 基线先于评估落盘（errata-b2-1 B2-P1-3）**：HEAD 基线循环（脚本 L273-316）位于候选扫描循环（L330 起）之前，含 FEATURE 全族 M1/M2 HEAD 基线补测字段（L296-306）。
7. **TIP short_px 落盘（errata-b2-1 B2-P2-1）**：`precheck_pair` 在 HEAD 状态下实测塌缩前相邻角对距离并落盘（脚本 L243-265、L307-311）。
8. **机器 verdict 如实**：`chosen is None → HYPOTHESIS_FALSIFIED`（脚本 L450-456），无叙述层降级，符合 spec L169 run_script_must 与 DEV-4 教训。
9. **回归口径**：A1/A2/A3 采用锚点到完整解析多边形边界最大距离（脚本 L134-147 `dist_to_polygon`、L376-377），符合 errata-b2-1 B2-P1-4 冻结的 D1 修正口径；阈值 1.0/1.5/1.0 与 spec L106 逐字一致（脚本 L52）。
10. **G0-REGRESSION 门（errata-b2-1 B2-P2-2）**：回归样本任一通道触发 → invalid_reasons（脚本 L368-371）；实际为空。
11. **禁令遵守**：不使用真实 PSD、不引用 8010 计数（脚本全文无相关引用）；判定表 hashes 与 b2-run-freeze.json 逐值一致（判定表 L6-11 ↔ freeze L8/L13/L18/L23/L28/L32）。

**结论：脚本逐条实现合读基线，无偏离发现。**（唯一注记：freeze 声明「清单于任何扫描输出产生之前落盘」（freeze L4），落盘先后顺序只读不可复核，但哈希交叉一致性支持该声明。）

## §3 判定表数值一致性核验

1. **HEAD 基线与预检自洽**：FEATURE 全族 `M2_head_max_px`=2.0（判定表 L48/L67/L86/L105/L124）与 trigger-precheck.json 全链基线 `apex0.nearest_anchor_px`=2.0（L48/L105/L162/L219/L276）逐值一致；G1-FEATURE removed=W−1（19/39/59/79/99，判定表 L32/L51/L70/L89/L108）与预检 points_removed 一致。TIP short_px：W8=7.071068、W12=11.045361（判定表 L133/L142）；19.026298 为 trigger-precheck.json W20 的 pair_sign_evidence.short_px（L33）——三值口径、来源自洽。
2. **关键 B 的 M 值与预注册预期一致**：B=6.0 行 m3_tip_all_triggered=true、M1_feature_max_px=M2_feature_max_px=1.0（L2801-2804）→ 符合 spec L115 预期可采纳集 ⊆{6.0}（若无 A2 则 6.0 可采纳）；B=10 行 FEATURE_W20 raw_level 触发、removed=19（L2827-2828）、M1_max=20.024984（L3166）决定性失败，与 HEAD M1_head（L47）逐位相同，符合 expected_structure 上界（B<10）。B=0.5–4.0 各行 M3=false（L623/L986/L1349/L1712/L2075），下界 B≥6 成立。
3. **空集判定成立性**：g1_failures=[]（L229）、corner_self_check_invalid_reasons=[]（L230）、admissible_B_px=[]（L3205）、chosen_B_px=null（L3207）；8 个 B 行 admissible 全 false，且除 B=10（M1 上界失败）外全部 7 行失败原因唯一为 A2_corner=false（如 L628、L2806、L3169）。**「全部 8 个 B 不可采纳、唯一未过门是 A2」的陈述与产物一致。**
4. **V3**：M1∈{1.0, 20.024984}、M2∈{1.0, 2.0}、M3∈{false,true}（L3183-3197），pass=true（L3198）。

## §4 A2 失效归因独立验证（含第三机制排除）

### 4.1 S_CORNER corner_apex_anchor_px 逐 B 取值（本 Critic 逐行抽取）

7 个计入样本 × 全部 8 个 B：

| 样本 | B=0.5/1.0/1.5/2.0/3.0/4.0/6.0/10.0（八行全部相同） |
|---|---|
| S_CORNER_20 | 2.000815（行号 506/869/1232/1595/1958/2321/2684/3047） |
| S_CORNER_30 | 1.429695（519/882/1245/1608/1971/2334/2697/3060） |
| S_CORNER_40 | 2.116776（532/895/1258/1621/1984/2347/2710/3073） |
| S_CORNER_50 | 3.214533（545/908/1271/1634/1997/2360/2723/3086） |
| S_CORNER_60 | 3.572677（558/921/1284/1647/2010/2373/2736/3099） |
| S_CORNER_75 | 5.933067（571/934/1297/1660/2023/2386/2749/3112） |
| S_CORNER_90 | 5.473943（584/947/1310/1673/2036/2399/2762/3125） |

**逐 B 恒定成立（8 行逐位相同）。** 同行 `raw_level_collapse_triggered=false`、`corner_level_collapse_triggered=false`（G0 断言通过），即候选 collapse 在全部 B 下对这些样本零作用。

### 4.2 与 B1 baseline（bound=null）对照

B1 synthetic-threshold-scan-errata1.json baseline（bound=null，L62-63）S_CORNER 行（L90-130）：2.000815 / 1.429697 / 2.116774 / 3.214534 / 3.572677 / 5.933069 / 5.473941。与 B2 值一致至 ≤2e-6 px（末位微差与 dev_to_polygon_px 的 4e-6 级微差同源：两脚本 corner_polygon 同参数（_b2_run_scan.py L96-101 ↔ run_newtask_b1_synthetic_errata1.py L55+），微差来自栅格化/锚点 5 位舍入的运行级噪声，不影响结论）。**B2 的 A2 失败值即 HEAD（无候选介入）的固有值。**

### 4.3 机制归因：_smooth_open(radius=9)，与 collapse 无关（第三机制排除）

contour_path 结构（curve_fit.py L463-529）：L472 raw 级 collapse → L479 _sharp_corners → L481 角点级 collapse → L482 _drop_short_corner_folds → 逐 span L508 `_smooth_open(raw_span, radius=9, endpoint_guard=guard)`（refine_err=None 分支）→ _span_segments 拟合出锚点。

- **排除 collapse**：判定表 G0 字段已证回归族两通道全 B 不触发（§4.1）；HEAD 基线 removed=0（判定表 L174-215）。
- **排除 _drop_short_corner_folds / fold_spans 分支**：S_CORNER 鼓包几何为顶边中点外凸三角形，底宽 = x1−x0 = **1200px**，高 h=400·tan(turn/2)∈[70.5, 400]px（_b2_run_scan.py L96-100）。_drop_short_corner_folds 非强制分支要求 lengths[1]/lengths[3]∈[8,30]、lengths[2]≤15、**mouth=|p3−p0|≤15**（curve_fit.py L263-264）——鼓包任意四角序列的 mouth 与侧翼均达数百至 1200px，条件不可满足；protected_tips 侧 _real_tip_apexes 要求闭合口袋 180≤area≤864、w≤42、h≤30（curve_fit.py L218），鼓包远超 → tips=()，不改变上述门槛。fold_spans 仅在实际删除 fold 时产生（L273-274），故 L494-496 的「fold span 直弦替换」分支亦不可达（若可达，apex 偏差将是弦长级而非 2-6px）。**第三机制排除。**
- **归因 _smooth_open**：V1 自检（判定表 L231-267）显示全部 7 个 S_CORNER 的 apex 均不在 _sharp_corners（turn≥60° 才被检测，curve_fit.py L182 `if turn>=.5:continue`；20°-60° 样本 apex 转角 <60°，75°/90° 亦未入册——approxPolyDP(eps=2) + 去重门所致，见 B1 脚本 L58-59 同款注释），且 apex_in_final_corners=false、apex_inside_span=true → apex 落入某 span **内部**。_smooth_open 为 19 点滑动均值（curve_fit.py L26-27），仅显式保护 span 端点（L28、L509 `span[0]=start_xy;span[-1]=end_xy`，注释 L478「Corners come from the raw outline so smoothing cannot round them off」），span 内部的 apex 鼓包尖点被均值拖离；偏差幅度随转角增大（2.00→5.93px）与滑动均值对更尖鼓包更强内收的机理一致。B1 脚本的同位置诊断字段 `smooth_r9_dev_at_apex_px`（run_newtask_b1_synthetic_errata1.py L208-212）即为此机制专设。

### 4.4 A2 度量对象属 smooth 域的证明

B1 中唯一候选变量是 smooth 输出端钳制（run_newtask_b1_synthetic_errata1.py L94-102 `smooth_open_bounded`，逐点位移钳至 bound；L144 仅作用于 _smooth_open 输出）。B1 各 bound 行 S_CORNER 值对 bound 剧烈响应：bound=0.25 时 S_CORNER_90 5.473941→0.25、S_CORNER_40→1.013022（B1 JSON L243/L219）；bound=0.5 时 S_CORNER_50→1.000266（L351）等。**候选只改 smooth、A2 值即变 → A2 度量对象在 smooth 域，B2 候选（只改 collapse）对其零影响 → A2 恒 false 与 B 无关，得证。**

**须修正的一处表述**：核验指令 C4 的前提「B1 的候选让 A2 通过（B1 JSON 中 admissible 行）」与产物**不符**——B1 的 `admissible_bounds: []`（B1 JSON L1410）、全部 8 个 bound 行 `A2_corner_protection: false`（L287/413/539/665/791/917/1043/1169），S_CORNER_20 在所有 bound 下 ≥2.000237>1.5（B1 自身 A2 也从未通过）。正确表述应为：「B1 的 bound 候选使 A2 值**响应**（证明度量对象属 smooth 域），但 A2 作为门在 B1 中亦从未通过」。此修正不动摇 §4.3 的归因，反而进一步说明 1.5px 的 A2 门对生产链 HEAD 而言本就不可达（预注册沿用 base_spec 冻结阈值时未对 HEAD 可达性做预检，属预注册阶段遗漏）。

### 4.5 与 scope_exclusions 的矛盾

spec L148（scope_exclusions 第 2 条）明确：「_smooth_open(radius=9) 对塌缩跳变的放大……属平滑算子域，由回归 A3 与执行阶段真实验收覆盖，**非 B2 判据**」。而回归门 A2 的度量对象（apex 处最终锚点偏差）恰恰只由 smooth 域产生（§4.3-4.4）。同一份冻结规格内部：A2 被排除出「B2 判据域」，又被 L114 per_B_rule 列为「须全通过」的门——口径错配在冻结文本中即已存在，B2 预注册两轮 Critic 均未检出。

## §5 性质裁定

**裁定：(ii) 预注册判据口径错配导致的构造性空集——H_valley_topology_bounded 未被 A2 检验，整体上假设未被本次运行真实证伪。** 严重级：**P1**（阻断 B2 结案；不构成 P0——运行本身忠实、可复现、无数据完整性问题）。

证据链：
1. 预注册合规层面：spec L106（A2≤1.5 逐字沿用 base_spec 冻结值）+ L113-116（per_B_rule 把 A2 列入「须全通过」）确实冻结了该判据；脚本忠实执行（§2），故 verdict=HYPOTHESIS_FALSIFIED 是**规则的正确产物**——这一点成立（L450-456、L3208）。
2. 科学效力层面：A2 值在全部 8 个 B 下逐位恒定且等于 HEAD/B1-baseline（§4.1-4.2），对 B2 候选的响应为零（§4.4）；唯一失效机制在 spec 自己声明「非 B2 判据」的 smooth 域（§4.5，spec L148）。该门在 HEAD 下即失败（B1 冻结产物早已记录同样失败值，见 §4.4 末段）——预注册阶段本可预知「A2 必然全 false」，属预注册文本的潜伏缺陷（B2-P1-1/NEW-1 同类：admissible 集按构造为空），两轮预注册 Critic 均未检出。
3. 假设自身的预测器全部命中：M3 下界（B≥6）、M1/M2 上界（B<10）、M4、G0、G1、角点级自检、V3 全部按 expected_structure（spec L115）实现，B=6.0 恰好落进预测可采纳点（§3.2）。若按回归门的合理语义（门 = 「候选不得使 HEAD 值恶化」，A2 在候选与 HEAD 下逐位一致 → 实际通过），可采纳集 = {6.0}，与预注册预期一致。换言之，本次运行的数据**支持**而非证伪该假设。
4. 与真实证伪的区分：真实证伪要求「假设的机制预测在候选生效的前提下落空」；此处唯一落空的判据对候选失明（对 B 恒定），不构成对 H_valley_topology_bounded 的检验。

## §6 主会话处置合规性核验

1. **STOP 合规**：verdict 保持机器字段 HYPOTHESIS_FALSIFIED（判定表 L3208），stop_conditions_triggered 如实记录「可采纳集合为空 → 假设证伪 → 停止、如实报告、回用户裁决」（L3209-3211），符合用户条款四.2 与 spec L117/L162。
2. **无 errata、无重跑、无放宽**：A2_TOL 保持冻结值 1.5（脚本 L52）；未发现任何 post-hoc 调整痕迹；判定表 R2_2_declaration（L3201-3204）与 v3（L3183-3199）字段如实。
3. **verdict 不应改写**：spec L157 明令「执行后修改本规格或已冻结运行产物」禁止，DEV-4 先例要求机器字段如实、不降级。**「保留 FALSIFIED + 汇报层说明 + 回用户裁决」是正确处置**；对构造性缺陷的更正只能走版本化 errata（DEV-1 先例），不得触碰已落盘产物。
4. **判定表/脚本需修正的字段**：无发现需要修正的机器字段。两处叙述层注记（不构成缺陷）：(a) §4.4 所述「B1 候选使 A2 通过」的表述若出现在主会话汇报层，应按 §4.4 更正为「响应但未通过」；(b) 判定表 L4-5「全部 8 个 B 不可采纳」成立，但汇报层应补充「除 B=10 外 7 个 B 的唯一失败门为 A2，且 A2 值逐 B 恒定等于 HEAD」——主会话已如此陈述，与产物一致。

## §7 建议路径（供用户裁决）

- **(a) 接受证伪结案**：规则依据 spec L117/L162、条款四.2。**不推荐**：将把一个判据域错配造成的构造性空集记为对假设的真实证伪，与预注册预期（可采纳 ⊆{6.0}）及本次数据（B=6.0 除 A2 外全过）矛盾；且与先例不一致——同类构造性空集缺陷 B2-P1-1/NEW-1 在执行前即被认定须 errata 闭合，而非据其结案。
- **(b)（推荐）认定判定链缺陷，授权 errata-b2-3 修正 A2 门口径后按同一 grid 重跑**。规则依据：
  - DEV-1 先例（errata-b2-1 L7）：冻结规格的偏离以版本化 errata 记录，不重写冻结件；errata-b2-1 B2-P1-1 先例：度量作用域与定义域冲突造成构造性空集 → 以 errata 显式化口径，本例是其复发（作用对象从「族作用域」变为「门的度量对象域」）。
  - errata-b2-1 B2-P1-3 先例：预注册引用失实/口径缺陷以 errata 改述并补执行要求。
  - 条款四.3：需要改变已冻结判据 → 回到用户裁决（spec L165 stop_conditions 第 4 条同旨）。errata-b2-3 属「判据口径修订」，正是该条款设计的使用场景。
  - **post-hoc 风险的隔离论证**（必须写入 errata）：A2 门在 HEAD 下不可达的事实先于 B2 执行即已冻结在案——B1 synthetic-threshold-scan-errata1.json baseline 行（bound=null）已记录 S_CORNER_20=2.000815>1.5，且 spec L148 自身声明 smooth 域非 B2 判据。即该缺陷在预注册冻结时点即可由既有冻结产物证明，非据 B2 运行结果调参；B2 运行仅使其显形。修订内容建议方向：A2 门改为「候选相对 HEAD 不恶化」（Δ=corner_apex_anchor_px(B)−HEAD ≤ 容差，或逐位一致即通过）或将 S_CORNER 度量对象改出 smooth 域；修订须先冻结、经 Critic 评审、再重跑（stop_conditions 第 3 条「按同一 base_spec 重跑并记 errata」同类流程）。
- **(c) 其他**：若用户不愿重跑，最低限度应将 B2 记为「假设未检验（判定链构造性空集）、B2 保持 open」而非「假设证伪结案」——账目层记录在新 errata/文档，已落盘判定表字段一律不改（spec L157、DEV-4）。不建议作为首选，因其留下「数据实际支持假设但账面显示证伪」的矛盾状态。

**综合建议：(b) 为主路径，附带 (c) 的账目层说明；无论何路径，均已按条款四.2 STOP，最终裁决权在用户。**

独立 Critic（上下文隔离）签发 —— 判定：B2 运行忠实合规，但 A2 门口径错配（smooth 域失效被当作 collapse 假设的判据）致可采纳集构造性为空，H_valley_topology_bounded 未被真实证伪；维持 FALSIFIED 字段不动，定级 P1，建议授权 errata-b2-3 修订 A2 口径经评审后同 grid 重跑，回用户裁决

（self_sha256 由主会话按约定补算）

---
主会话转录注记（2026-12-04）：本报告正文由 Critic 撰写、主会话逐字转录落盘，一字未改。

报告文件 hash（self_sha256，约定同 a0-threshold-freeze.json：对本行之前全部文件字节计算，去除末尾一个 CRLF）：97c4c6f7f9152439f89a7bcbf52123b07543252c9da615f46a4c1c6e9226493d

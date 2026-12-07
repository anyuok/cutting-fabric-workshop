# 第十三轮上下文隔离 Critic 报告：A1-v2 规格 v4 复审（2026-12-04，r1 + 聚焦复审 r2 + 微验证 r3）

- 评审对象：a1-v2-spec-v4.json（SPEC-ONLY 修订；唯一行为变更=选项 (a) 管线重排）。r1 判定时不批准（1 个 P1 + 5 个 P2）；修正后 r2 复审发现 1 个未关闭 P2（P2-A 截断句）；r3 微验证确认全部关闭。
- v4 定稿 sha256=c3c0ba429a5057540df2f58d36e963db0aa5ee0b79de760bfd65b7cfd04db629（r1 评审初版 a93f7592...、r1 修正版 bac4eeb8... 由本报告留档）；对照表 self_sha256=6900b63b3f97b2e13b06abb222df7199ee8eed06d1eb20b0c99a6622a8f53a82；本环境无命令执行能力，哈希作内容级核对，字节级复验由 freeze 协议在执行时强制完成。

## r1（初审）：不批准 —— 1 个 P1 + 5 个 P2

- **R1 管线重排 — 通过。** stage_B_detection 精确定义裁决顺序：(1)-(3) 候选生成（与 v3 逐字同）→ (4) 逐候选细化（±r_center、枚举序线性升序取模 n、1e-12 同容差、平局取先遇者）→ (5) 逐 refined 候选门判（残差+phi 判据；失败者记录 (phi, 双残差) 且永不进 NMS）→ (6) NMS 仅 gate-passed（refined phi 降序、1e-12 平局按候选 index 升序、min_arc≤R_nms 抑制、keep/suppress 全记录）→ (7) 最终 accepted=过门且 NMS 存活 → (8) refined apex。机制论证：v3 失败链中 idx=11/12 在 v4 第 5 步门判失败、永不进 NMS，真 apex 以 refined phi 参与 NMS 并存活——失败模式在机制上被消除且未放宽任何判据。
- **R2 术语单义 — 通过**（gate-passed candidate / accepted detection 单义，历史分析效力不推翻，第 6 步 already-accepted 读法自洽）。
- **R3 stage A 不变性 — 通过**（不用 NMS、共享算子全部候选、常量与设计窗不变、G0a/G0b 全量重跑且 v3 31/33 不沿用；candidate_operator_single_definition 与 v3 逐字一致）。
- **R4 不变项完整性 — 通过**（键级比对：truth/frame/coverage/M1-M4 正文/v1、v2 结论边界/inheritance/inputs_and_hashes/G1-G8 正文逐字未动；G0a/G0b 仅追加注记；meta-rule 只增不删）。
- **R5 第十二轮 P2 五项 — 全部落文且可执行**（候选级诊断字段、candidate_FP 全预门候选分类+双计数器分开、平局规则钉死、freeze 字节级复验、JSONL 运行日志）。
- **R6 失败链证明与 G0 重述 — 基本通过**（failure_chain_mechanical_proof_ruling_5 满足用户三.5；G0a「joint reading」悬空、G0b 悬空分号——P2）。
- **R7 配额与授权边界 — 通过**（v4_quota_note 齐备；authorization_boundary 与用户裁决六一致；script_and_freeze_protocol 正确；v3 六项哈希逐项一致；revision_history v4 条目约定与 v3 一致）。
- **R8 对照表准确性 — 通过**（12 条逐条抽查一致）。
- **R9 — 发现 P1-1 与 P2 若干（见下）。**
- **P1-1（修正前唯一阻断项）**：constants_derivation_protocol.freeze_within_run 逐字沿用 v3 文本（freeze 引用 a1-v2-spec-v3.json），与 script_and_freeze_protocol（a1-v2-freeze-v4.json 引用 a1-v2-spec-v4.json）在同一规格内形成两个互斥的 freeze 锚定声明——freeze 是整个链条的字节级锚点，定级 P1，修正后方可提交执行授权。
- **P2（初审）**：P2-1 G0a/G0b [v4] 注记文字未完成；P2-2 候选级诊断缺细化前 phi；P2-3 tie_break 括号等价声明在回绕场景为假；P2-4 stage_B_detection 丢失作用域短语「for each block B1..B4 and each contour:」；P2-5 对照表第 5 行 delta=20/170 归属笔误。
- **规范性判断**：脚本重排可局限在 detect_contour 单函数（约 30 行级改动），plateau_candidates 与 stage-A 推导路径完全不触及，与 stage_A_invariance 兼容；「伪候选通过门判」残留风险定性为可接受（其按预注册判据即合法检测，若偏离真顶点>1.5px 则 G0b 诚实失败且候选级诊断可完整呈现；基于 v3 数据发生概率低），无需再加规则钉死。

## r2（聚焦复审）：P1-1 与 P2-2/3/4/5 关闭；P2-1 的 G0b 半项复发（P2-A）

- P1-1 关闭：freeze_within_run 修正为引用 a1-v2-spec-v4.json + 显式取代注记，与 script_and_freeze_protocol 自洽，全文不再有矛盾残留。
- P2-2/3/4/5 关闭：pre-refinement phi 已增列；tie_break 改为枚举序操作性规则统一适用（回绕时先遇者不必为最低 raw index，旧假命题无残留）；作用域短语已恢复；对照表行 5 已修正并重算 self_sha256。
- **P2-A（r2 新发现）**：G0b [v4] 注记仍截断于「(stated in the base text, restated 」——括号未闭合。操作性判据在截断点前已完整，故不计 P1，但预注册判定文本中的悬空文字必须补全。
- 行为判据核验：判定表 G1-G8/overall/truth_validity 正文未动；NMS 语义与平局规则一致；共享算子/覆盖界/M1-M4/stage_A_invariance 在且与裁决一致。
- 观察项：reviews/2026-12-04-newtask-a1-v2-v4-spec-critic.md 当时未落盘（本报告即该引用的落盘文件）。

## r3（微验证）：全部关闭 —— 最终判定

- G0b 字符串完整闭合（终于是「...delta=20/170 stay executed-not-gated (stated in the base text, restated here for the v4 re-run).」）；判定表 12 键与 detector_pipeline 长字符串句法完整、无其他悬空文本。
- 单点修复确认：stage_B_detection 起句、freeze_within_run、tie_break、output_tables 均保持 r2 认定状态，未引入行为判据变化。
- 哈希声明一致性（内容级）：v4 spec=c3c0ba42...、对照表同步一致、self_sha256=6900b63b... 自洽。

## 最终判定

**第十三轮 P1/P2 全部关闭，v4 规格无未关闭 P0/P1，可提交用户申请 v4 执行授权。**

- 对照表修订记录：v4 定稿=c3c0ba42...（r1 初版 a93f7592...、r1 修正版 bac4eeb8... 由本报告留档，两初版均未被任何执行产物引用，属纯文本修正链）。
- 交付链齐备：a1-v2-spec-v4.json（新文件）、newtask-a1-v2-v4-diff-2026-12-04.md（修订对照表）、本报告、全部文件哈希。
- 提醒：v4 执行授权须由用户单独给出；执行时脚本重排限于 detect_contour 及诊断/日志输出，plateau_candidates 与 stage-A 推导行为不变；新 freeze（a1-v2-freeze-v4.json）须对本报告记录的 c3c0ba42... 做字节级复验；G0a/G0b 全量重跑，v3 31/33 不沿用；M1-M4 元规则继续有效，v4 M2/M3 配额未用。

---

报告文件 hash（self_sha256，约定同 a0-threshold-freeze.json：对本行之前全部文件字节计算）：74951fefa4e6966aaf18077c57a322962abf75f5095225a4595f7f37009fe968

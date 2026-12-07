# 第十轮上下文隔离 Critic 报告：A1-v2 规格 v3 修订稿复审（2026-12-04）

- 评审对象：`output/tests/artifacts/data/newtask-a1-v2/a1-v2-spec-v3.json`（评审时版本，声明 sha256=2eff6c48…；本环境无命令执行能力，哈希作内容级核对，字节级留待用户/执行环境）。v2 前身核对未被修改（0de896e5…）。
- 背景：v2 执行 stageA G0 门失败（G0a 通过且有意义、G0b 失败 20/34）；第九轮 Critic 证实失败账目成立；用户裁决批准 v3 规格修订+隔离 Critic（裁决三至七六组强制要求，见 v3 规格内 user_ruling_2026_12_04_scope）。

## 最终判定：不批准（唯一 P1-1，措辞级，可立即修复）

两项用户点名判定均获明确通过：**V1 共享算子连锁效应——正确处理**（候选定义改为单一共享算子，stage A 推导三处与 stage B 检测第 3 步引用同一 candidate_operator_single_definition，无调用点特例；v2 常量经 v2_run_constants_void_ruling_3_2 明确作废且公式/输入区分正确；G0a 要求重报候选计数与域内接受数；无残留判定性 strict-local-maxima 措辞）。**V4 失败语义元规则——完整落文**（M1–M4 与裁决六逐条对应；Critic 判定先于重跑；单规格最多一次并全程留痕；无输出崩溃单独归类不计配额；历史注记如实记录 v2 一次 M4 崩溃+一次 M2 无效判定；与 truth_validity 语义无冲突）。

## V1–V8 结论

- V1 共享算子连锁效应：通过（见上）。
- V2 选项 B 钉死：通过。五条强制规则全部落文且可机械判定：等值容差 1e-9；center=start+floor((len-1)/2)（偶数游程取下中，约定已声明，残差 ≤ 半步由 r_center=3 吸收）；W_max=2K+1=49 及论证；S_stair/S_corner/真实数据统一生效；平台剖面自检输出（P2-2）。delta=90 验算数学成立（run_start=apex-2、floor(4/2)=2、center=apex）。台阶平台折叠后 φ≈0 拒绝论证成立（两侧支撑同在一条全局直线上）。整条轮廓等值（直边 t≡0）退化情形被正确处理（无 run 邻居→无候选）。
- V3 覆盖判据：通过。判据机械且先于执行固定（2·g·sin(alpha_int/2)≥1px，g=4 → interior≥14.36°，钉死 15°；delta≤165°）；数值核对 interior=15° 处边缘距 1.045px≥1px ✓、interior=10° 处 0.698px<1px ✓；四个真实目标（interior 116.57/90/80.13/79.47）均在覆盖内；1.5px 容差未放宽；超采样未采纳；无失败样本特例。
- V4 元规则：通过（见上）。
- V5 v1 归档限制：通过（revision_history v1 条目已标注内容级重建/非原始字节/哈希不可复现/不得作字节级或闭环证据）。
- V6 一致性回归：通过（G0b 文本、S_corner_construction、stage_B_detection、known_limitations、inheritance 表按裁决范围改动；帧统一/真值协议/FP 分类/命中判据/G1–G8 未被无意改动；anti_reverse_derivation_checklist 新增 v2_constants_void 与 coverage_boundary）。
- V7 新缺陷搜索：无 P0/P1 级新问题。P2 级观察：pre-smoothing 后台阶 turn 场可能产生宽于 49 的最大游程致候选全弃→phi_stair_max 空集→s* 语义仍良定义（空集=0 语义在位，G0 将 honest stop）；W_max 保守方向已声明；「1px 分辨率单位」论证独立于 v2 170 观测（即栅格像素本身）已显式声明。
- V8 执行就绪性：通过（算子伪代码级明确、自检输出字段明确、G0b 必需集与 out-of-scope 样本执行/报告路径明确、freeze 引用 v3 文件）。

## P0/P1/P2

- **P0：无。**
- **P1-1（阻断，措辞级）：G0b 必需样本计数错误。** spec 多处写「34 required」：{20..165 步长 5}=30+4 对照=34 个样本集，但 theta_corner 由一致性界恒 ≥23.4183°>20°，delta=20 永不满足 G0b 前置条件 delta≥theta_corner，门判必需数应为 **33**；且「34 required; delta=20 not required」同句自相矛盾。修复：将全部前瞻性计数改为「34-sample set, 33 gated（delta=20 恒不满足前置条件）」；注意 v2 历史记录（20/34）正确保留（v2 当时样本集 35、delta=20 不入门→34 门判）。修复后做聚焦复审（第十一轮）。
- **P2（非阻断，随 v3 执行一并处理）：** ①P2-1 argmax 决胜规则：center refinement「keep the index maximizing phi」平局未定义——建议在 v3 执行脚本自检输出中记录平局频率（平局影响被 ±r_center=3 细化吸收，但规则应钉死）；②算子全空集 flag 在位但应确保 s* 回退 flag 在结果报告中显式呈现（同 P2-B 惯例）；③output_tables 为引用式继承（"unchanged from v2 plus…"），建议执行时在结果文件中显式列出全部输出键；④pre-smoothing 语义建议在脚本实现注释中重申「s 是方向场弦半长、h 是转角窗半宽」，避免实现混淆；⑤历史 M2 无效判定为事后判定（第九轮），v3 的 M2 要求 Critic 先于重跑——已如实声明，无需改动。

---

报告文件 hash（self_sha256，约定同 a0-threshold-freeze.json：对本行之前全部文件字节计算）：a8bf04e48b04d8c83ded69cf5bad5447987c80c22f0ce59bf6b2fa882915658e

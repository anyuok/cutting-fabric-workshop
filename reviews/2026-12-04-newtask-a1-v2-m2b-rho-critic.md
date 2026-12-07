# 第十六轮上下文隔离 Critic 报告：A1-v2 M2-B（rho_side native 换算补正）复核（2026-12-04）

- 复核对象：用户裁决三.4 授权的「rho_side 换算补正」诊断重跑（脚本 `audit_newtask_a1_v2_m2b_rho.py` sha256=c81a9973…；单次运行 t_start=15:44:04 / t_end=16:03:25 / duration=1161.246s / exit 0）。只读评审，未修改任何文件；本环境无命令执行能力，哈希作内容级三方互证，未独立重算。

## 最终判定

**无 P0 / 无 P1。M2-B 补正诊断账目成立、证据完整、结论如实且边界守住——可提交用户。**（3 项 P2 为文书/披露级，已由执行方以一次性补注处理，不改判定、不改产物。）

## W1-W7 结论

- W1 范围忠实性——通过。仅 B2/B4（块过滤 native-only、targets 硬限 B2）、唯一常量差异为 rho_side（1.127262 → 1.9010857312252978 / 7.11967043216097），s/h/theta_cand/K/g/theta_corner/R_nms/r_center/K_fp/R_shallow/hit_tol 两趟逐项相同（B2 K=40、hit_tol=2.5296946；B4 K=152、hit_tol=9.4738452）；两趟在同一执行内完成；未重跑 work 帧/stage A/truth；未改 theta_corner/theta_cand/1.5px work 定义/NMS/FP 分类/覆盖界/truth 协议/失败语义；`would_pass_under_converted_rho` 仅诊断不入任何门；无新阈值、work 推导公式未收窄。
- W2 完整性校验与不覆盖——通过。spec 字节级 c3c0ba42…、constants c9bfc628…/truth 2149d254… 对 freeze-stage2 校验、m2 脚本哈希绑定 8c32be4c…；写路径仅三个新文件；results-v4（script d62f8115…、overall=False）、results-v4-native-correction（8c32be4c…）、runlog-v4（8 行）、runlog-correction（2 行）、冻结文件内容级未动。
- W3 双取值对比——通过。pre_gate 两趟一致（B2 13042、B4 4962）；B2 335→367 / 132→142 / FP 0→0；B4 2010→2465 / 448→514 / straight 0→**10** / shallow 0→0 / other 448→504；gates work 全真、native G8=false、changed={G8:[true,false]}；四目标×两趟共 8 处 hit=true。
- W4 门判失败候选诊断完备性——通过。rejected_audit 逐块 12707 / 2952 / 12675 / 2497 合计 **30,831** 条，与落盘文件条目数一致；每块 fp_class_at_refined 之和恰等于 rejected_total（无漏记）；by_reason 仅 side_residual_above_rho_side 与 phi_below_theta_corner（refinement_window_unavailable 与 pass_apex_undefined 计数为 0，脚本对其亦落盘）；would_pass_under_converted_rho = 32（B2）/455（B4），与实测门判增量 335→367、2010→2465 **完全相等**（独立交叉验证该诊断口径正确，接受增量 10/66 为其子集）；字段齐备（candidate_index、pre_refine_phi_deg、refined_index、refined_phi_deg、side_residuals_px、gate_result/gate_reason、nms、fp_class_pre_gate、fp_class_at_refined 及线/圆拟合量、arc_to_nearest_accepted_px、contour_len_px、label/region）。
- W5 结论与边界——通过。报告如实报告 G8 换算后为假（B4 10 个 accepted straight_FP）并按裁决三.5 判为 H-角-v3 在 native 帧（8010 侧）证伪、声明不得再调参；G6 证据完整后判为可采信；G4/G5 保留为诊断；边界六条与裁决三.4/三.5 逐条对应，无越权。
- W6 文书补正落实——通过。裁决页 §二 已补 rho_side 并标明 v4 与前次修正重跑均遗漏；8010 hit_tol 统一 9.473845；签名段已按第十五轮 r3 原文补写并披露；修正诊断报告 §二/§四.2/修订记录落实；两文件 self_sha256 已重算。
- W7 一致性抽查——通过。脚本哈希 c81a9973… 三方一致（报告/results/rejected 文件）；时间与 duration 与 runlog 单行逐字一致；命中距离两趟完全相同（1.5726/1.5498/0.7115/0.2877）。

## P2（不阻断，已一次性补注）

- P2-1：修正诊断报告原引用的裁决页哈希 d3bfd079… 为签署版，补正后为 1b189295…，指针已同步并加补注。
- P2-2：results 中 native 趟 `would_pass_under_converted_rho=0` 为按构造置零（非实测），报告 §三 已补注。
- P2-3：门判通过但被 NMS 压制（及 pass_apex_undefined）的候选未逐条落盘——裁决三.4 只要求门判失败候选完整诊断，不构成缺陷；可解释门判增量与接受增量之差（B2 +32→+10；B4 +455→+66），报告已备查。
- 另注：裁决页 §二 8831 hit_tol 写作 2.52969，盘上精确值 2.5296946023532656，属既有显示舍入。


## 补记（2026-12-04，用户裁决四.4）：region 复用缺陷为新发现

- 本轮（第十六轮）W1–W7 核查范围不包含 region 级轮廓复用；用户于本轮之后指出：v4 / M2 / M2-B 三个脚本同一写法 `contour_cache.setdefault(blk["layer_index"], blk["contours"])` （另有 iter_regions work 帧 `entry["work"]` 按层缓存）导致同 layer_index 的后续 region 复用首个 region 的轮廓，8010 侧全部 7 个文件 distinct_detection_signatures=1。
- 该缺陷**不影响本报告已核的结论方向**：M2-B 账目、rho_side 换算正确性、双取值对比数值、门判失败候选诊断的字段完备性与 would_pass↔门判增量互证均成立；受影响的是**计数口径**——8010 侧候选计数与 accepted FP 计数被 region 重复放大（M2-B 的 10 条 straight_FP 实为 2 组独立几何 × 5 个重复 region；v4 的 G7=84 实为 3 个独立 FP × 28 个重复 region）。
- 依用户裁决二：G8 翻假与 H-角-v3 双侧证伪的方向性结论保留，但「10 个」「84 个」不得作为独立缺陷计数；8010 侧「FP 门候选总体可审计」尚未真正成立；A1-v2 未收口，A2 不授权。
- 后续：region 复用缺陷的只读核查（逐 region layer_index/轮廓指纹/alpha_shape/node_count + 去重独立计数 + 影响面）由用户裁决三.4 单独授权执行；若确认需按 region 去重重算，属新规格范围（另行预注册 + 隔离 Critic + 单独授权）。

## 评审判定句

M2-B 补正诊断账目成立、证据完整（30,831 条门判失败候选全量落盘 + 双取值对比 + would_pass 与门判增量独立互证）、结论如实（G8 换算后为假 → native 帧证伪，未调参）且边界守住（不覆盖既有产物、v4 OVERALL=False 成立、非新 M2、配额仍耗尽、A2 不授权）——可提交用户。

---

报告文件 hash（self_sha256，约定同 a0-threshold-freeze.json：对本行之前全部文件字节计算）：`be30f8abefe167ff8e2b1c42da21a33c66388abf2bf579a54cc2834fc9b71672`

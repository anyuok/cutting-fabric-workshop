# 第十四轮上下文隔离 Critic 报告：A1-v2 v4 执行账目复核（2026-12-04）

- 评审对象：v4 执行（用户授权 2026-12-04，范围=a1-v2-spec-v4 检测器原型）。本环境无命令执行能力，哈希作内容级核对。
- 必读：newtask-a1-v2-v4-report-2026-12-04.md（执行报告，更正后 self_sha256=d6b66b73…）、a1-v2-spec-v4.json（c3c0ba42…）、v4 脚本（d62f8115…）与 v3 归档（6009aee1…）、v4 产物六件（freeze 2ee9fad8…/constants c9bfc628…/truth 2149d254…/freeze-stage2 1f87556a…/results 42e8160e…/runlog cf7fd358…）。

## 最终判定

**批准：v4 执行账目成立（附 P1-1 更正事项，已更正归档），失败语义与元规则遵守，无未关闭 P0/P1，可提交用户裁决。**

## R1-R9 结论

- R1 管线重排忠实性——通过。detect_contour 逐步对上 spec stage_B_detection（细化枚举序/1e-12 同容差/先遇者平局、失败者记录且 continue 在 passed.append 之前、NMS 仅 passed 且按 refined phi 降序/候选 index 升序、压制者+弧距落盘、accepted=过门∧存活）；plateau_candidates 与 cmd_stageA 推导段与 v3 归档逐字相同；术语单义在代码与产物落实（gate_passed_total/accepted/pre_gate_fp/fp_totals 分离）。
- R2 stageA——通过。常量重推导与 v3 同值（推导代码未动，重推导而非沿用成立）；G0a 9754/3766/0 联合判读；G0b 33 门判样本、delta=20/170 executed-not-gated。
- R3 delta=160/165 失败链——结论成立，证据有一处误引（P1-1）：报告初稿把 delta=165 cand0 的数字（pre 163.7325→ref 221、phi 165.0513、残差 (0,0.4719)）误写到 delta=160；盘上 delta=160 cand0 实为 pre 159.5069→refined idx 3、phi 160.5045、残差 (0,0.4436)、kept。链机械结论（伪候选门判失败不进 NMS、真 apex kept、best 0.5139<=1.5）不受影响；P1-1 已更正。
- R4 detect 判定——通过。GATES 与块级数据/runlog 一致；G1/G2 hit 证据、G3 的 1 个压线 straight_FP（1.1018<=1.127262）、G7 的 84 个（同值重复簇）、双 FP 计数器分离且 fp0 用 accepted 计数、四组块级计数与平局事件全部一致。
- R5 native 帧换算缺陷——三项全部机械证实：(a) iter_regions native 硬编码 scale=(1,1)（work 帧 0.59295）；(b) cmd_detect 以 work 坐标对比 native 检测（盘上 B2 truth_apex_block_px=[149.6917,114.7137] 即 work 坐标；placket_outer best [252.054,191.9509] vs 真值 native [252.4519,193.4586]=1.559 native px=0.924 work px 应判 HIT，报告值 128.2327 系帧错配）；(c) block_constants native f=1→K=24 native px/hit_tol=1.5 native px，spec 要求 c_native=c_work/s_bar 且禁复用 work 常量（正确窗 K=40）。G4/G5/G6 判定确被污染不可解释；G3/G7（work 帧同帧）不受影响；G8 通过同受窗瑕疵影响（报告已声明）。
- R6 M4 中止账目——主体通过。4 次中止均无判定产出、未动 M2/M3 配额；最终 detect 为 runlog 中唯一完整运行；truth 三次成功运行与「逐字节一致/第三次刷新 freeze-stage2」相容（pre_fix 快照 2149d254=最终哈希）；apex=None 修复定性机械必然（accepted 由 apex 点定义），唯其同时排除出 NMS 超出 spec 字面（保守方向、本轮无门判定影响，P2-2）。P2-1：runlog 缺中止 #1/#4 条目（计数 2 vs 叙述 4，审计 trail 以时间线重构互补）。
- R7 M1/M2 语义——通过。判定终结、不重跑、不调规则、无 v5 自动化；M2 无效化路径描述准确；无越权决定。
- R8 报告数字——除 R3 一处外全部一致（四对照、delta=170 1.5083、delta=20 拒绝、块级计数、FP 明细、hit 距离等）。
- R9 分级：P1-1（已更正）；P2-1 runlog 条目缺口；P2-2 apex-None NMS 排除超字面；P2-3 freeze-v4 script_sha256 在最终链不被消费（绑定由 freeze-stage2 承担，可接受弱点）；P2-4 中止 #1 无盘上佐证。

## 规范性判断（供用户裁决，不做决定）

- M2 门槛已达：spec c_native=c_work/s_bar、禁复用 work 常量 vs 盘上 B2 s_bar=1.0、truth_apex_block_px=work 坐标——机器可查矛盾，机械对照证据齐备。
- rho_side 泄漏（G3 1 个、G7 84 个压线 straight_FP）定性为合成推导常量对真实数据的边界发现（非规格缺陷、fp 分类按 spec 执行无误）；处理属新判据设计，需另行规格修订。
- 正确窗预期：placket_outer 0.924 work px 很可能 HIT；placket_inner/U底 native best 远离真值（phi 165/178 反平行为主），可能真失败也可能新窗（K=40）产生不同检测集——需正确窗下重验。
- 用户裁决选项：(a) G4/G5/G6 是否 M2 无效化；(b) 重跑范围（仅 B2/B4 或全部 native 块）；(c) rho_side 泄漏处理路径；(d) P1-1 已更正，可裁决。

---

报告文件 hash（self_sha256，约定同 a0-threshold-freeze.json：对本行之前全部文件字节计算）：44c78f3b4eeb91da8e326a5c85a094d5e9a583bce523a5b22a5af16c06bb50fe

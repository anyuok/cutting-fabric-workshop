# 第十五轮上下文隔离 Critic 报告：A1-v2 M2 无效化裁决页签署评审（2026-12-04，r1 + r2 + r3）

- 评审对象：M2 无效化裁决页 `output/tests/artifacts/documents/newtask-a1-v2-m2-invalidation-ruling-2026-12-04.md`（签署后 self_sha256=d3bfd079…）及其引用的 M2 修正脚本 `audit_newtask_a1_v2_m2_native.py`（sha256=8c32be4c…，派生自 v4 脚本 d62f8115…，v4 原样保留）。用户裁决二.3 要求：重跑前须有一份明确的 M2 无效化裁决页，由上下文隔离 Critic 签名并给出报告 hash；无需重做全量第十四轮。本环境无命令执行能力，哈希作内容级核对。

## r1（签署评审）：不签署 —— 1 个 P1

- S1 无效化范围——通过：B2 G4/G5/G6 + B4 G8（含 G8 通过）全部判无效；work 帧 G1/G2/G3/G7 与 stage A/G0 明示不受影响；v4 results-v4 与 OVERALL=False 原样保留。
- S2 机械对照——通过：spec 五处引文逐字一致（resolution_frame_unification，c3c0ba42…）；盘上证据（B2/B4 scale=(1.0,1.0)、s_bar=1.0、K=24、hit_tol=1.5、truth_apex_block_px=work 坐标、best 128.2327）与 results-v4 一致；换算算术复核（8831 K=40、hit_tol≈2.5297；8010 s_bar=0.15833064、K=152、hit_tol≈9.4745；0.9247 work px < 1.5）全部正确。
- S3 配额声明——通过（与 meta-rule 与 v4_quota_note 一致）。
- S4 重跑范围承诺 vs 脚本——除 P1 外通过（仅 native、真实 scale、region-scale apex 换算、rha(c/s_bar)、hit_tol=1.5/s_bar、真值仅来自冻结输入、新文件输出、G3/G7 不可触及、dispatch 仅 detect-native-m2）；P1-1：脚本尾 log_run/print 引用已不存在的键 payload["overall_pass"]（实际为 m2_diagnostic_overall_pass）→ results 写盘后 KeyError，runlog-correction 行永不产出——直接违背裁决页 §四.5 产物承诺，不可直接执行。
- S5 P2-1 addendum——通过（两条中止条目如实标注补录/近似时间戳、原 runlog 不动、apex=None 保守处理与「后续规格必须预注册」落文）。
- S6 越权检查——通过（无超出用户裁决二范围的新决定）。

## r2（聚焦复审）：键名 P1-1 关闭；新 P1-1 + P2-1

- 键名 P1-1 关闭：L1179 定义、L1187/L1190 引用全部为 m2_diagnostic_overall_pass，无残留；修复仅此两处；dispatch/块过滤/iter_regions/apex 换算/gates/写路径抽查与 r1 认定一致。
- 新 P1-1：执行方账目声明 correction runlog 已写 abort 行，但盘上不存在该文件——账目与盘上证据不符（首次写入命令在 PowerShell 静默失败）。
- 新 P2-1：_build_m2_script.py 未包含两处键名修复，重放将生成带缺陷脚本，派生链不可复现。
- 观察项：脚本 sha256 声明级一致，建议在执行环境补独立重算。

## r3（微验证）：全部关闭 —— 最终判定

- correction runlog 存在且首条 abort 条目要素齐备（无产物、M4 类、不占配额、PowerShell 静默失败如实注明、哈希更新 8a6bbdca→8c32be4c）。
- builder 第 11 步 rep 与盘上脚本逐字符吻合、重放字节一致（8c32be4c…）；派生链完整可复现（v4 脚本 d62f8115… 原样保留 → builder 十项替换+键名修复 → 盘上脚本）。
- 裁决页 §四.4 声明值=8c32be4c… 三方吻合（builder↔脚本↔裁决页）。

## 最终判定（签名）

**P1-1/P2-1 关闭，M2 裁决页可签署。**

- 判定句：第 1、2、3 项核对全部通过，P1-1（中止留痕盘上佐证）与 P2-1（builder 同步键名修复）两项均以盘上证据关闭，无新问题。
- 评审范围句：本轮为第 15 轮 r3 隔离微验证，仅核验两项关闭及签署条件，不重开 r1/r2 已通过项；只读操作，未修改任何文件，哈希一致性依据三方文本机械吻合而非独立重算。
- 签名行：Round-15 isolated Critic: APPROVED — M2 无效化范围（B2 G4/G5/G6 与 B4 G8，native 帧几何）正确且未波及 work 帧 G1/G2/G3/G7 与 v4 OVERALL=False；裁决页第二节机械对照成立且机器可查；v4 的 M2/M3 配额因本次无效化+一次修正重跑一次性耗尽，abort 留痕不占配额；修正重跑范围（仅 B2/B4）与派生脚本（builder 十项替换+键名修复，sha256=8c32be4c…）逐项一致。

执行备注：带缺陷脚本的首次运行（15:02:07）在产出任何输出前被终止（M4 式中止，已记入 correction runlog）；修复后单次重跑于 15:13:18 启动。

---

报告文件 hash（self_sha256，约定同 a0-threshold-freeze.json：对本行之前全部文件字节计算）：16abf40b7e3089db5aa41aff73205ded6d5e0743884a6de831f50aa80c8f1917

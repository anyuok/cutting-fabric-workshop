# 第十七轮上下文隔离 Critic 报告：region 复用缺陷只读核查复核（2026-12-04，r1 + r2 + r3）

- 复核对象：用户裁决三.4 授权的「region 复用缺陷」只读核查（脚本 `audit_region_reuse_readonly.py` sha256=14c053f1…；第 1 次运行 16:18:35 被终止且无产物，第 2 次单次完整运行 16:28:19→16:42:59、duration=879.702s、exit 0）。只读评审，未修改任何文件；本环境无命令执行能力，哈希作内容级三方互证。

## 最终判定（签署）

**第十七轮 P1/P2 全部关闭，region 复用缺陷只读核查账目成立、证据充分、计数口径更正准确、边界守住——可提交用户。**

- 判定句：P1-1'（报告 §一 产物行 runlog 哈希已为 bd0e80ef…，旧值 dda0f08a… 双处标注「已失效，不得引用」，与 §六 及盘上 runlog 三者一致）、P2-A（abort 行 t_end 标注为补写时刻、中止时刻由 t_start=16:18:35 标识）、P2-B（人工前置插入 vs 脚本 append 语义已披露，且与脚本 L46-50/386-388 代码事实相符）全部关闭；报告 self_sha256=8df89b8c… 唯一且居文末，runlog 仍 2 行未改；未引入新表述失实。
- 评审范围句：r3 仅核三项（§一 产物行哈希一致性、P2-A/P2-B 披露落文、self_sha256 与 runlog 行数自洽 + 新失实排查），只读；r1/r2 已通过项未重开；哈希为内容级互证，未独立重算。
- 签名行：**Round-17 isolated Critic: APPROVED** — 第十七轮 P1/P2 全部关闭，region 复用缺陷只读核查账目成立、证据充分、计数口径更正准确、边界守住——可提交用户。

## r1（初审）：技术证据链全通过，1 项 P1（账目失实）

- X1 范围忠实性——通过。脚本对 detect_contour / plateau_candidates / cmd_detect / cmd_truth 的出现仅为文档字符串与 JSON 文本，无任何调用；唯一几何入口为 `m2.iter_regions(...)`；写路径仅 OUT 与 RUNLOG 两个新文件；既有产物内容级未动（audit JSON head.inputs 记录 results_v4 42e8160e…/results_rho af44f3bf…/rejected ee4e4cd7…/m2 脚本 8c32be4c…，git_head=6cab598）。
- X3 共享与丢弃点——通过。8831 四 label 两帧 layer_sharing=[]；8010 每文件恰一个 layer_index；work 帧 distinct_own_contours_fp=1 而 distinct_alpha_native_fp=28/10/5（entry["work"] 按层缓存丢弃）；native 帧 distinct_own_contours_fp=28/10/5 且 would_discard=27/9/4（contour_cache 丢弃）；两处丢弃点代码定位明确（v4 L1017 / m2 L1047 / m2b L105；entry["work"] v4 L498-503 / m2 L520-525）。
- X4 关键问题回答——通过。报告明确：per-region 裁剪本应且确实产生不同轮廓（native 28/28 轮廓指纹互异，例 8010_4xl3 前片1-16=be26b119d89b / 前片1-17=9c43430839a8；work 帧 28/28 裁剪 alpha 指纹互异）；`contour_cache` 无注释声明「同层同轮廓」，仅可确证为性能捷径，region 级结果确实不同且未被使用。
- X5 去重计数——通过。v4 G7 84→独立 3（×28）；v4 G3 独立 1；v4 B2 native 独立 2/2/2；M2-B G8 10→独立 2（×5，phi=26.9291/4.9721 与 26.8259/5.263）；独立候选数（native 趟 19/532、19/532、106/2968、24/240、26/260、82/410、4/20；v4 work 趟 130/3640、130/3640、74/2072、148/1480、146/1460、1039/5195、4/20）；门判失败候选去重 8010 独立 140（work）/118（native）、8831 独立=记录（12707/12675，dup=0）；8831_k1_XS 在 rho=work 趟的 1 对重复签名（门襟外-XS/门襟里-XS）layer_index 不同 → 真实几何重复而非缓存缺陷（盘上依据）。
- X6 影响面——通过。truth：`all_target_regions_are_first_for_their_layer_index=true`、`layer_sharing_in_target_label=[]`、verdict=NOT affected；G0a/G0b 与 stage A 为合成总体（CANVAS_STAIR/CANVAS_CORNER，cmd_stageA），不经 iter_regions/contour_cache；B1/B2 8831 无共享且签名各异 → G1/G2/G4/G5 不受影响；B3/B4 无目标 apex；8010 计数被放大、候选总体去重后方可审计。
- X7 边界——通过。仅计数口径核查；未改判定/判据、未重跑检测器、未消耗配额；明确「若需按 region 去重重算属新规格范围（另行预注册+Critic+授权），不得在本轮重跑」；保留 G8 翻假与双侧证伪方向但按独立数陈述规模。
- X8 文书补正——通过。10→2 组×5、84→3×28、M2-B 指针（26aeeb79…）、第十六轮补记均落盘，四份文书 self_sha256 互洽。
- **P1-1（r1 阻断项）**：报告 §一称中止「已记入 runlog 首行」，但盘上 runlog 仅 1 行完整运行；且脚本 log_run 仅在 main() 末尾调用（L386，在 OUT.write_text L385 之后），被 kill 的运行不可能自写 abort 行 → 执行账目失实。

## r2（聚焦复核）：P1-1 与 P2-1/P2-2 关闭；新 P1-1' + P2-A/P2-B

- P1-1 关闭：runlog 现 2 行，首行 backfill abort 条目要素齐备（stage 含 abort、t_start=16:18:35、exit_code=null、artifacts_written=[]、标注 BACKFILL 与 PowerShell 静默失败、注明被 kill 运行不能自写 abort 行、注明性能数字为控制台观测）；次行完整运行行未被改动。
- P2-1 关闭（报告已披露 `_summarize_audit.py` 为只读、仅 print）；P2-2 关闭（~120s/5s 双处标注为控制台观测、无盘上证据）。
- **P1-1'（新）**：报告 §一 产物行仍写旧哈希 dda0f08a…，与 §六/盘上 bd0e80ef… 不一致。
- P2-A：abort 行 t_end=16:48:14 晚于完整运行结束，未标注为补写时刻；P2-B：backfill 行为人工前置插入（脚本为 append 语义）未披露。

## r3（微验证）：全部关闭

- §一 产物行已为 bd0e80ef… 且旧值标注「已失效，不得引用」；§六 与盘上 runlog 三者一致；全文无未加限定的旧值引用。
- 「runlog 补写说明」行四项披露齐备（人工前置插入 / 原完整运行行未改动 / t_end 为补写时刻 / 中止时刻由 t_start 标识），与脚本 L46-50、L386-388 代码事实相符。
- 报告 self_sha256=8df89b8c… 唯一且居文末；runlog 仍 2 行未改；未引入新表述失实。

## 复核结论要点（供用户）

1. 缺陷定位：`iter_regions` work 帧 `entry["work"]` 按层缓存 + `cmd_detect` `contour_cache` 按 layer_index 缓存，两处丢弃 per-region 裁剪结果；per-region 裁剪本身工作正常且结果互不相同（native 28/28、work alpha 28/28）。
2. 计数口径：G7=84 → 独立 3；M2-B G8=10 → 独立 2；G3=1 不变；8831 侧无放大（唯一 1 对重复为真实几何重复）。
3. 影响面：G0a/G0b、stage A、truth、B1/B2 命中门（G1/G2/G4/G5）均不受影响；8010 侧 FP 与候选计数被放大，候选总体去重后方可审计（独立门判失败候选 140/118 条）。
4. 边界：未改判定/判据、未重跑检测器、未消耗配额；若需按 region 去重重算属新规格范围，须另行预注册 + 隔离 Critic + 单独授权。

---

报告文件 hash（self_sha256，约定同 a0-threshold-freeze.json：对本行之前全部文件字节计算）：b8de750ba5729da69680434ef565c006f4b3cf66722a9e97cf81055b34894851
